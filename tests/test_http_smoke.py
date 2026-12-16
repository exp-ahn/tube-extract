"""Real loopback smoke check where the environment permits socket binding."""

import errno
import json
import threading
import unittest
import urllib.error
import urllib.request

from tube_extract.server import App, Server


class HttpSmokeTests(unittest.TestCase):
    def test_real_loopback_authentication(self):
        app = App()
        try:
            server = Server(('127.0.0.1', 0), app)
        except OSError as error:
            if error.errno in {errno.EPERM, errno.EACCES}:
                self.skipTest('실행 환경에서 localhost 포트 열기 금지')
            raise
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def cleanup():
            server.shutdown(); server.server_close(); thread.join(timeout=3)
        self.addCleanup(cleanup)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        base = f'http://127.0.0.1:{server.server_port}'
        with opener.open(base + '/health', timeout=5) as response:
            self.assertEqual(json.load(response)['app'], 'tube-extract')
        with self.assertRaises(urllib.error.HTTPError) as failure:
            opener.open(base + '/api/jobs', timeout=5)
        self.assertEqual(failure.exception.code, 401)
        failure.exception.close()
        request = urllib.request.Request(base + '/api/jobs', headers={'Authorization': f'Bearer {app.token}'})
        with opener.open(request, timeout=5) as response:
            self.assertEqual(json.load(response), {'active': None})
