"""Exercise real HTTP handlers in memory: no localhost port required."""

import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tube_extract import environment
from tube_extract.jobs import Job
from tube_extract.server import App, Handler
from tests.test_jobs import wait_done


class MemorySocket:
    def __init__(self, raw):
        self.input = io.BytesIO(raw)
        self.output = io.BytesIO()
    def makefile(self, *args, **kwargs):
        return self.input
    def sendall(self, data):
        self.output.write(data)
    def settimeout(self, value):
        pass


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app = App(token='test-only-token')
        self.server = SimpleNamespace(server_port=8765, app=self.app)
        self.temp = tempfile.TemporaryDirectory(dir=environment.ROOT / '.cache')
        self.addCleanup(self.temp.cleanup)
        self.meta = {'id': 'metadata', 'video_id': 'dQw4w9WgXcQ', 'title': '한글 제목: 테스트/파일',
                     'url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'duration': .4,
                     'tracks': [{'id': 'manual:ko', 'code': 'ko', 'source': 'manual'}], 'created': __import__('time').time()}
        self.app.extractor.metadata['metadata'] = self.meta

    def request(self, path, data=None, token=True, host='127.0.0.1:8765', origin=None):
        method = 'GET' if data is None else 'POST'
        body = json.dumps(data).encode() if data is not None else b''
        lines = [f'{method} {path} HTTP/1.1', f'Host: {host}', 'Connection: close']
        if token:
            lines.append('Authorization: Bearer test-only-token')
        if origin:
            lines.append(f'Origin: {origin}')
        if data is not None:
            lines += ['Content-Type: application/json', f'Content-Length: {len(body)}']
        socket = MemorySocket(('\r\n'.join(lines) + '\r\n\r\n').encode() + body)
        Handler(socket, ('127.0.0.1', 12345), self.server)
        raw = socket.output.getvalue()
        headers, response = raw.split(b'\r\n\r\n', 1)
        status = int(headers.split(b' ')[1])
        return status, response, headers

    def payload(self, **kwargs):
        return dict(metadata_id='metadata', formats=['txt', 'srt'], output_dir=self.temp.name, **kwargs)

    def test_auth_host_and_origin_protection(self):
        self.assertEqual(self.request('/api/jobs', token=False)[0], 401)
        self.assertEqual(self.request('/api/jobs', host='evil.test')[0], 403)
        self.assertEqual(self.request('/api/jobs', {}, origin='https://evil.test')[0], 403)
        self.assertEqual(self.request('/api/jobs?token=test-only-token', token=False)[0], 401)
        self.assertEqual(self.request('/api/jobs', origin='http://127.0.0.1:8765')[0], 200)

    def test_static_files_and_traversal(self):
        status, body, headers = self.request('/', token=False)
        self.assertEqual(status, 200)
        self.assertIn('도움말'.encode(), body)
        self.assertIn(b'Content-Security-Policy', headers)
        self.assertEqual(self.request('/../../launch.py', token=False)[0], 404)

    def test_invalid_urls_and_formats_rejected_before_job(self):
        self.assertEqual(self.request('/api/preview', {'url': 'http://localhost/secret'})[0], 400)
        self.assertEqual(self.request('/api/extract', dict(metadata_id='metadata', formats=['exe']))[0], 400)
        self.assertFalse(self.app.jobs.jobs)
        self.assertEqual(self.request('http://[')[0], 400)

    def test_no_captions_guide_and_missing_whisper(self):
        self.meta['tracks'] = []
        status, body, _ = self.request('/api/extract', self.payload())
        self.assertEqual(status, 400)
        self.assertIn('MP3 추출', json.loads(body)['error'])
        with patch('tube_extract.environment.stt_available', return_value=False):
            status, body, _ = self.request('/api/extract', self.payload(stt='always'))
            self.assertEqual(status, 400)
            self.assertIn('Whisper가 아직 설치', json.loads(body)['error'])

    def test_expired_metadata_and_relative_output(self):
        self.meta['created'] = 0
        self.assertIn('만료', json.loads(self.request('/api/extract', self.payload())[1])['error'])
        self.meta['created'] = __import__('time').time()
        payload = self.payload(); payload['output_dir'] = '../other'
        self.assertEqual(self.request('/api/extract', payload)[0], 400)

    def test_subtitle_export_zip_and_download_headers(self):
        cues = [{'start': 0, 'end': 1, 'text': '한글 자막 테스트입니다.'}]
        with patch.object(self.app.extractor, 'download_subtitles', return_value=cues):
            status, body, _ = self.request('/api/extract', self.payload())
            self.assertEqual(status, 202)
            job = self.app.jobs.jobs[json.loads(body)['id']]
            state = wait_done(job)
        self.assertEqual(state['state'], 'done', state['error'])
        self.assertEqual(job.output_dir.stat().st_mode & 0o777, 0o700)
        self.assertEqual(len(state['files']), 3)
        self.assertEqual(len(list(job.output_dir.glob('*.txt'))), 1)
        self.assertEqual(next(job.output_dir.glob('*.txt')).read_text(), cues[0]['text'] + '\n')
        archive = next(job.output_dir.glob('*.zip'))
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(len(bundle.namelist()), 2)
            self.assertTrue(all('/' not in name for name in bundle.namelist()))
        download = self.app.download_url(job.id, 0)
        status, body, headers = self.request(download, token=False)
        self.assertEqual(status, 200)
        self.assertIn(b"filename*=UTF-8''", headers)
        self.assertIn('한글 자막'.encode(), body)
        self.assertEqual(self.request(f'/api/jobs/{job.id}/files/999')[0], 404)
        self.assertNotIn('test-only-token', download)
        self.assertEqual(self.request(f'/api/jobs/{job.id}/files/0?token=test-only-token', token=False)[0], 401)
        self.assertEqual(self.request(download.replace('/files/0?', '/files/1?'), token=False)[0], 401)
        self.assertEqual(self.request(download.replace('signature=', 'signature=x'), token=False)[0], 401)
        with patch('tube_extract.server.time.time', return_value=__import__('time').time() + 1000):
            self.assertEqual(self.request(download, token=False)[0], 401)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg 필요')
    def test_real_ffmpeg_mp3_export(self):
        def audio(job, url, work):
            path = work / 'audio.wav'
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.3', str(path)], check=True)
            return path
        request = self.payload(); request['formats'] = ['mp3']
        with patch.object(self.app.extractor, 'download_audio', side_effect=audio):
            status, body, _ = self.request('/api/extract', request)
            job = self.app.jobs.jobs[json.loads(body)['id']]
            state = wait_done(job)
        self.assertEqual(state['state'], 'done', state['error'])
        self.assertEqual(len(job.files), 1)
        result = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', str(job.files[0])], text=True)
        self.assertIn('mp3', result)

    def test_cancellation_endpoint(self):
        job = Job('test'); self.app.jobs.jobs[job.id] = job
        self.assertEqual(self.request(f'/api/jobs/{job.id}/cancel', {})[0], 200)
        self.assertTrue(job.cancelled.is_set())

    def test_generated_file_replaced_by_symlink_is_not_downloaded(self):
        target = Path(self.temp.name) / 'private'; target.write_text('private')
        link = Path(self.temp.name) / 'output.txt'; link.symlink_to(target)
        job = Job('test'); job.add_file(link); self.app.jobs.jobs[job.id] = job
        self.assertEqual(self.request(self.app.download_url(job.id, 0), token=False)[0], 404)

    def test_download_failure_can_fallback_to_whisper(self):
        with patch('tube_extract.environment.stt_available', return_value=True), \
             patch('tube_extract.environment.executable', side_effect=lambda name: f'/test-tools/{name}'), \
             patch.object(self.app.extractor, 'download_subtitles', side_effect=RuntimeError('subtitle failed')), \
             patch.object(self.app.extractor, 'download_audio', return_value=Path('/test-audio')), \
             patch.object(self.app.extractor, 'transcribe', return_value=[{'start': 0, 'end': 1, 'text': 'Whisper 결과'}]):
            job = Job('extract')
            result = self.app.extractor.extract(job, self.payload(stt='fallback'))
        self.assertIn('Whisper', result['source'])
        self.assertIn('Whisper 결과', next(path for path in job.files if path.suffix == '.txt').read_text())


if __name__ == '__main__':
    unittest.main()
