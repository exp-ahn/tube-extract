import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tube_extract import environment
from tube_extract.private_files import open_private, private_directory, write_private_json

spec = importlib.util.spec_from_file_location('check_release', environment.ROOT / 'scripts' / 'check_release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class PortabilityTests(unittest.TestCase):
    def test_venv_architecture_and_python_compatibility(self):
        for machine, version, package, expected in [('arm64', [3, 12], True, True), ('x86_64', [3, 12], True, False),
                                                    ('arm64', [3, 15], True, False), ('arm64', [3, 12], False, False)]:
            result = subprocess.CompletedProcess([], 0, json.dumps(dict(machine=machine, version=version, package=package)))
            with self.subTest(machine=machine, version=version, package=package), \
                 patch.object(environment.platform, 'machine', return_value='arm64'), \
                 patch.object(environment.subprocess, 'run', return_value=result):
                self.assertEqual(environment.python_compatible(Path(sys.executable), 'mlx_whisper'), expected)

    def test_missing_or_broken_venv_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(environment, 'STT_PYTHON', Path(temp) / 'missing'):
                self.assertFalse(environment.stt_available())
        with patch.object(environment.subprocess, 'run', side_effect=OSError('wrong architecture')):
            self.assertFalse(environment.python_compatible(Path(sys.executable)))

    def test_rosetta_detection(self):
        with patch.object(environment.platform, 'system', return_value='Darwin'), \
             patch.object(environment.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '1\n')):
            self.assertTrue(environment.is_translated())

    def test_custom_brew_tool_path_with_spaces(self):
        with tempfile.TemporaryDirectory(prefix='경로 공백 ') as temp:
            binary = Path(temp) / 'bin' / 'ffmpeg'
            binary.parent.mkdir(); binary.write_text('#!/bin/sh\n'); binary.chmod(0o755)
            with patch.object(environment.shutil, 'which', return_value=None), \
                 patch.object(environment.platform, 'machine', return_value='x86_64'), \
                 patch.dict(os.environ, {'HOMEBREW_PREFIX': temp}):
                self.assertEqual(environment.executable('ffmpeg'), str(binary))

    def test_runtime_permissions_and_atomic_json(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / 'runtime'; private_directory(directory)
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
            path = directory / 'state.json'; path.write_text('{}'); path.chmod(0o644)
            with open_private(path) as handle:
                self.assertEqual(json.load(handle), {})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            write_private_json(path, {'test': True})
            self.assertEqual(json.loads(path.read_text()), {'test': True})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_symlinks_and_hardlinks_cannot_be_lock_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); original = root / 'original'; original.write_text('untouched')
            symlink = root / 'symlink'; symlink.symlink_to(original)
            with self.assertRaises((OSError, ValueError)):
                open_private(symlink)
            link = root / 'hardlink'; os.link(original, link)
            with self.assertRaises(ValueError):
                open_private(link)
            directory = root / 'linked-directory'; directory.symlink_to(root)
            with self.assertRaises(ValueError):
                private_directory(directory)
            self.assertEqual(original.read_text(), 'untouched')

    def test_release_scan_redacts_and_catches_private_files(self):
        personal = '/' + 'Users' + '/example-person/project'
        key = 'ghp_' + 'x' * 36
        problems = release.inspect_file('README.md', personal + '\n' + key)
        self.assertEqual(len(problems), 2)
        self.assertNotIn(key, str(problems))
        self.assertTrue(release.inspect_file('.runtime/server.json', '{}'))
        self.assertTrue(release.inspect_file('.venv-stt-backup-123/lib/example.py', ''))
        self.assertTrue(release.inspect_file('cookies.txt', ''))
        self.assertFalse(release.inspect_file('.env.example', 'API_KEY='))

    def test_release_scans_tracked_ignored_files_too(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(['git', 'init', '-q', temp], check=True)
            root = Path(temp); (root / '.gitignore').write_text('.runtime/\n')
            (root / '.runtime').mkdir(); (root / '.runtime' / 'server.json').write_text('{}')
            subprocess.run(['git', '-C', temp, 'add', '-f', '.runtime/server.json'], check=True)
            self.assertIn('.runtime/server.json', release.candidates(root))


@unittest.skipUnless(shutil.which('zsh'), 'zsh 필요')
class LauncherTests(unittest.TestCase):
    def shell(self, source, *args, **kwargs):
        return subprocess.run(['zsh', '-c', source, 'test-shell', *map(str, args)], cwd=environment.ROOT,
                              text=True, capture_output=True, timeout=30, **kwargs)

    def test_common_root_survives_spaces_korean_and_unrelated_cwd(self):
        with tempfile.TemporaryDirectory(prefix='앱 공백 ') as temp:
            root = Path(temp); (root / 'scripts').mkdir()
            shutil.copyfile(environment.ROOT / 'scripts' / 'common.zsh', root / 'scripts' / 'common.zsh')
            result = self.shell('cd /; source "$1"; print -r -- "$TUBE_PROJECT_ROOT"', root / 'scripts' / 'common.zsh')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(root.resolve()))

    def test_python_probe_rejects_wrong_arch_and_handles_spaces(self):
        with tempfile.TemporaryDirectory(prefix='python 경로 ') as temp:
            root = Path(temp); compatible = root / 'python3.12'; wrong = root / 'python3.13'
            compatible.write_text('#!/bin/sh\nexit 0\n'); compatible.chmod(0o755)
            wrong.write_text('#!/bin/sh\nexit 1\n'); wrong.chmod(0o755)
            code = 'source scripts/common.zsh; export PATH="$1:/usr/bin:/bin"; tube_find_python whisper; print -r -- "$TUBE_PYTHON"'
            result = self.shell(code, root)
            self.assertEqual(result.stdout.strip(), str(compatible))
            compatible.unlink()
            result = self.shell(code, root)
            self.assertEqual(result.stdout.strip(), '')

    def test_setup_and_start_check_never_install_or_launch(self):
        # Stub only installer functions in a copied project: the real brew cannot run.
        with tempfile.TemporaryDirectory(prefix='설치 테스트 ') as temp:
            root = Path(temp); (root / 'scripts').mkdir()
            (root / 'scripts' / 'common.zsh').write_text('''
TUBE_PROJECT_ROOT="${${(%):-%x}:A:h:h}"
tube_native() { return 0; }
tube_prepare_path() { :; }
tube_report() { print CHECK_ONLY; return 0; }
tube_pause() { :; }
''')
            for name in ['Setup.command', 'Start.command']:
                shutil.copyfile(environment.ROOT / name, root / name)
                result = subprocess.run(['zsh', str(root / name), '--check'], capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), 'CHECK_ONLY')
            self.assertFalse((root / '.runtime').exists())

    def test_setup_installs_missing_tools_then_starts_and_stops_on_failure(self):
        with tempfile.TemporaryDirectory(prefix='설치 공백 ') as temp:
            root = Path(temp); (root / 'scripts').mkdir()
            shutil.copyfile(environment.ROOT / 'Setup.command', root / 'Setup.command')
            (root / 'Start.command').write_text('print START >> "$TUBE_TEST_LOG"\n')
            brew = root / 'fake-brew'
            brew.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TUBE_TEST_LOG"\nexit "${TUBE_TEST_FAIL:-0}"\n')
            brew.chmod(0o755)
            (root / 'scripts' / 'common.zsh').write_text('''
TUBE_PROJECT_ROOT="${${(%):-%x}:A:h:h}"
TUBE_BREW="$TUBE_PROJECT_ROOT/fake-brew"
tube_native() { return 0; }
tube_prepare_path() { :; }
tube_find_python() { return 1; }
whence() { return 1; }
tube_report() { return 0; }
tube_pause() { :; }
''')
            env = os.environ.copy(); log = root / 'events'; env['TUBE_TEST_LOG'] = str(log)
            result = subprocess.run(['zsh', str(root / 'Setup.command'), '--without-whisper'], env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(log.read_text().splitlines(), ['install python@3.12 yt-dlp ffmpeg deno', 'START'])
            log.unlink(); env['TUBE_TEST_FAIL'] = '1'
            result = subprocess.run(['zsh', str(root / 'Setup.command'), '--without-whisper'], env=env, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('START', log.read_text())

    def test_setup_reuses_complete_manual_environment_without_homebrew(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'scripts').mkdir()
            shutil.copyfile(environment.ROOT / 'Setup.command', root / 'Setup.command')
            (root / 'scripts' / 'common.zsh').write_text('''
TUBE_PROJECT_ROOT="${${(%):-%x}:A:h:h}"
TUBE_BREW=""
tube_native() { return 0; }
tube_prepare_path() { :; }
tube_find_python() { return 0; }
whence() { return 0; }
tube_report() { return 0; }
tube_pause() { :; }
''')
            result = subprocess.run(['zsh', str(root / 'Setup.command'), '--without-whisper', '--no-start'], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('brew.sh', result.stdout)

    def test_setup_checks_whisper_before_prompt_and_does_not_reinstall(self):
        with tempfile.TemporaryDirectory(prefix='Whisper 설치 확인 ') as temp:
            root = Path(temp); (root / 'scripts').mkdir()
            shutil.copyfile(environment.ROOT / 'Setup.command', root / 'Setup.command')
            python = root / 'fake-python'
            python.write_text('''#!/bin/sh
printf '%s\\n' "${2:-INSTALL}" >> "$TUBE_TEST_LOG"
case "$2" in
  --check) exit "$TUBE_TEST_STT_MISSING" ;;
  --info) printf '1.7GB - 나중에 설치 권장\\n' ;;
esac
''')
            python.chmod(0o755)
            (root / 'scripts' / 'common.zsh').write_text('''
TUBE_PROJECT_ROOT="${${(%):-%x}:A:h:h}"
TUBE_BREW=""
TUBE_PYTHON="$TUBE_PROJECT_ROOT/fake-python"
tube_native() { return 0; }
tube_prepare_path() { :; }
tube_find_python() { return 0; }
whence() { return 0; }
tube_report() { return 0; }
tube_pause() { :; }
''')
            log = root / 'events'
            env = dict(os.environ, TUBE_TEST_LOG=str(log), TUBE_TEST_STT_MISSING='0')
            result = subprocess.run(['zsh', str(root / 'Setup.command'), '--no-start'],
                                    env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(log.read_text().splitlines(), ['--check'])
            self.assertNotIn('1.7GB', result.stdout)
            log.unlink(); env['TUBE_TEST_STT_MISSING'] = '1'
            result = subprocess.run(['zsh', str(root / 'Setup.command'), '--no-start'],
                                    env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(log.read_text().splitlines(), ['--check', '--info'])
            self.assertIn('나중에 설치 권장', result.stdout)
