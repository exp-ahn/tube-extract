"""Offline cache readiness, without ML packages or real model downloads."""

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tube_extract.environment import ROOT
from tube_extract.whisper_models import SPECS, cached_snapshot, model_info, snapshot_ready, weight_ready


class WhisperModelsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name)

    def snapshot(self, backend='mlx', model='small', revision='a' * 40):
        spec = SPECS[backend][model]
        folder = self.cache / ('models--' + spec.repo.replace('/', '--')) / 'snapshots' / revision
        folder.mkdir(parents=True)
        (folder / 'config.json').write_text('{"dims": 1}')
        return folder, spec

    def npz(self, path):
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('weight.npy', b'mock tensor data')

    def test_config_only_is_partial_and_complete_weights_are_downloaded(self):
        self.assertEqual(model_info('mlx', 'small', self.cache)['state'], 'missing')
        folder, spec = self.snapshot()
        self.assertIsNone(cached_snapshot('mlx', 'small', self.cache))
        self.assertEqual(model_info('mlx', 'small', self.cache)['state'], 'partial')
        self.npz(folder / spec.weight_file)
        info = model_info('mlx', 'small', self.cache)
        self.assertTrue(info['downloaded'])
        self.assertEqual(info['state'], 'downloaded')
        self.assertEqual(info['size_label'], '약 481MB')

    def test_truncated_npz_and_incomplete_symlink_are_not_ready(self):
        folder, spec = self.snapshot()
        weight = folder / spec.weight_file
        self.npz(weight)
        original = weight.read_bytes()
        weight.write_bytes(original[:-10])
        self.assertFalse(snapshot_ready(folder, spec))
        weight.unlink()
        unfinished = folder / 'blob.incomplete'
        unfinished.write_bytes(original)
        weight.symlink_to(unfinished.name)
        self.assertFalse(snapshot_ready(folder, spec))

    def test_safetensors_requires_complete_data(self):
        folder, spec = self.snapshot(model='turbo')
        weight = folder / spec.weight_file
        header = json.dumps({'weight': {'dtype': 'F32', 'shape': [1], 'data_offsets': [0, 4]}}).encode()
        weight.write_bytes(struct.pack('<Q', len(header)) + header + b'1234')
        self.assertTrue(snapshot_ready(folder, spec))
        weight.write_bytes(weight.read_bytes()[:-1])
        self.assertFalse(weight_ready(weight))

    def test_cpu_requires_tokenizer_vocabulary_and_atomic_model(self):
        folder, spec = self.snapshot('faster', 'turbo')
        with (folder / spec.weight_file).open('wb') as handle:
            handle.truncate(1_000_000)
        self.assertFalse(snapshot_ready(folder, spec))
        for name in spec.required_files:
            if name != 'config.json':
                (folder / name).write_text('{}')
        self.assertTrue(snapshot_ready(folder, spec))
        (folder / 'config.json').write_text('invalid json')
        self.assertFalse(snapshot_ready(folder, spec))

    def test_partial_main_uses_complete_previous_snapshot(self):
        complete, spec = self.snapshot(revision='a' * 40)
        self.npz(complete / spec.weight_file)
        partial, _ = self.snapshot(revision='b' * 40)
        refs = partial.parent.parent / 'refs'
        refs.mkdir()
        (refs / 'main').write_text('b' * 40)
        self.assertEqual(cached_snapshot('mlx', 'small', self.cache), complete)

    def test_info_only_prints_storage_and_later_recommendation(self):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'setup_whisper.py'), '--info'],
                                capture_output=True, text=True, check=True, cwd=self.cache)
        self.assertIn('1.7GB', result.stdout)
        self.assertIn('모델 용량은 별도', result.stdout)
        self.assertIn('나중에 설치', result.stdout)
        self.assertEqual(list(self.cache.iterdir()), [])
