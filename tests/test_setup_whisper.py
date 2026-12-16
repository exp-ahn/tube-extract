"""Whisper setup stays idle when a compatible engine is already present."""

import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tube_extract import environment

spec = importlib.util.spec_from_file_location('setup_whisper', environment.ROOT / 'scripts' / 'setup_whisper.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class WhisperSetupTests(unittest.TestCase):
    def test_ready_environment_skips_venv_pip_and_storage_warning(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(setup, 'ROOT', Path(temp)), \
             patch.object(setup.environment, 'stt_available', return_value=True), \
             patch.object(setup.environment, 'is_translated', return_value=False), \
             patch.object(setup.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(setup.main(), 0)
            run.assert_not_called()
            self.assertIn('재설치를 건너뜁니다', output.getvalue())
            self.assertNotIn('1.7GB', output.getvalue())
            self.assertFalse((Path(temp) / '.venv-stt').exists())

    def test_missing_or_incompatible_environment_requires_setup(self):
        with patch.object(setup.environment, 'is_translated', return_value=False), \
             patch.object(setup.environment, 'stt_available', return_value=False):
            self.assertFalse(setup.whisper_ready())

    def test_linked_environment_is_not_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'elsewhere').mkdir()
            (root / '.venv-stt').symlink_to(root / 'elsewhere', target_is_directory=True)
            with patch.object(setup, 'ROOT', root), patch.object(setup.environment, 'stt_available', return_value=True):
                self.assertFalse(setup.whisper_ready())
