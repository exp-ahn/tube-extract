"""Validate worker offsets/progress with simulated engines, no model download."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tube_extract.environment import ROOT

spec = importlib.util.spec_from_file_location('whisper_worker', ROOT / 'scripts' / 'whisper_worker.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class WhisperWorkerTests(unittest.TestCase):
    def run_worker(self, backend, model):
        with tempfile.TemporaryDirectory(dir=ROOT / '.cache') as temp:
            snapshot = Mock(return_value='/local/model')
            mlx = Mock(return_value={'segments': [{'start': .1, 'end': 1, 'text': '테스트'}]})
            cpu_model = Mock()
            cpu_model.transcribe.side_effect = lambda *a, **k: (iter([SimpleNamespace(start=.1, end=1, text='테스트')]), None)
            constructor = Mock(return_value=cpu_model)
            modules = {'huggingface_hub': SimpleNamespace(snapshot_download=snapshot),
                       'mlx_whisper': SimpleNamespace(transcribe=mlx),
                       'faster_whisper': SimpleNamespace(WhisperModel=constructor)}
            argv = ['worker', '--audio', '/test/audio.webm', '--work', temp, '--model', model, '--language', 'ko', '--backend', backend]
            output = io.StringIO()
            with patch.dict(sys.modules, modules), patch.object(sys, 'argv', argv), \
                 patch.object(worker.subprocess, 'check_output', return_value='240.5'), \
                 patch.object(worker.subprocess, 'run') as convert, contextlib.redirect_stdout(output):
                worker.main()
            cues = json.loads((Path(temp) / 'transcript.json').read_text())
            self.assertEqual([cue['start'] for cue in cues], [.1, 120.1, 240.1])
            self.assertEqual(cues[-1]['end'], 240.5)
            self.assertEqual(convert.call_count, 3)
            updates = [json.loads(line.removeprefix('__STT__')) for line in output.getvalue().splitlines()]
            self.assertEqual(updates[-1], {'phase': 'chunk', 'done': 3, 'total': 3})
            return snapshot, mlx, constructor

    def test_mlx_korean_offsets_and_progress(self):
        snapshot, engine, _ = self.run_worker('mlx', 'small')
        snapshot.assert_called_once_with('mlx-community/whisper-small-mlx')
        self.assertEqual(engine.call_args.kwargs['language'], 'ko')
        self.assertFalse(engine.call_args.kwargs['condition_on_previous_text'])

    def test_cpu_turbo_uses_int8_and_local_model(self):
        snapshot, _, engine = self.run_worker('faster', 'turbo')
        snapshot.assert_called_once_with('dropbox-dash/faster-whisper-large-v3-turbo')
        engine.assert_called_once_with('/local/model', device='cpu', compute_type='int8')
