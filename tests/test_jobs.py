import sys
import threading
import time
import unittest

from tube_extract.jobs import Cancelled, Job, JobManager, friendly_error, run_process


def wait_done(job):
    deadline = time.monotonic() + 8
    while job.state == 'running' and time.monotonic() < deadline:
        time.sleep(.02)
    if job.state == 'running':
        raise AssertionError('작업 종료 시간 초과')
    return job.snapshot()


class JobTests(unittest.TestCase):
    def test_cancel_silent_child(self):
        job = Job('test')
        timer = threading.Timer(.25, job.cancelled.set)
        timer.start()
        started = time.monotonic()
        with self.assertRaises(Cancelled):
            run_process(job, [sys.executable, '-c', 'import time; time.sleep(60)'])
        self.assertLess(time.monotonic() - started, 4)
        timer.join()

    def test_nonzero_process_reports_network_help(self):
        with self.assertRaisesRegex(RuntimeError, '인터넷 연결'):
            run_process(Job('test'), [sys.executable, '-c', "import sys; print('Failed to resolve nodename'); sys.exit(1)"])

    def test_timeout_and_stderr_capture(self):
        with self.assertRaisesRegex(RuntimeError, '제한을 초과'):
            run_process(Job('test'), [sys.executable, '-c', 'import time; time.sleep(60)'], timeout=.1)
        text = run_process(Job('test'), [sys.executable, '-c', "import sys; print('hello', file=sys.stderr)"])
        self.assertIn('hello', text)

    def test_only_one_job_and_recovery_after_error(self):
        manager = JobManager()
        gate = threading.Event()
        job = manager.start('test', lambda job: gate.wait(5))
        with self.assertRaisesRegex(ValueError, '진행 중'):
            manager.start('test', lambda job: None)
        gate.set(); self.assertEqual(wait_done(job)['state'], 'done')
        def fail(job):
            raise RuntimeError('test error')
        failed = manager.start('test', fail)
        self.assertEqual(wait_done(failed)['state'], 'error')
        recovery = manager.start('test', lambda job: {'ok': True})
        self.assertEqual(wait_done(recovery)['result'], {'ok': True})

    def test_user_facing_error_types(self):
        for raw, expected in [('HTTP Error 429', '요청을 일시 제한'), ('Sign in to confirm', '로그인'),
                              ('No space left on device', '저장 공간'), ('Permission denied', '접근 권한')]:
            self.assertIn(expected, friendly_error(raw))
