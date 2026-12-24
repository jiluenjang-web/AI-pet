import importlib.util
import io
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('mock_health_advice', Path(__file__).resolve().parents[1] / 'tools/mock-health-advice.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Reply(io.BytesIO):
    status = 200
    def __init__(self, payload):
        super().__init__(json.dumps(payload).encode())


class MockAdviceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='ai-pet-python-mock-')
        self.database = str(Path(self.directory.name) / 'mock.sqlite')
        self.mock = module.MockAdvice(self.database, 'http://127.0.0.1:1', 0, 'completed', retry_delays=(0, 0))
        self.notifications = []
        self.mock.notify_later = self.notifications.append

    def tearDown(self):
        self.mock.db.close()
        self.directory.cleanup()

    def test_cancel_before_start_is_durable_and_late_start_does_not_execute(self):
        status, response = self.mock.cancel('late')
        self.assertEqual((status, response['status']), (200, 'cancelled'))
        self.mock.db.close()
        self.mock = module.MockAdvice(self.database, 'http://127.0.0.1:1', 0, 'completed', retry_delays=(0, 0))
        self.mock.notify_later = self.notifications.append
        with patch.object(self.mock, 'run') as run:
            self.assertEqual(self.mock.start('late'), {'health_advice_request_id': 'late'})
            run.assert_not_called()
        self.assertEqual(self.mock.get('late')['status'], 'cancelled')
        self.assertIn('late', self.notifications)

    def test_duplicate_processing_start_creates_only_one_worker(self):
        started = threading.Event()
        with patch.object(self.mock, 'run', side_effect=lambda *_: started.set()) as run:
            self.mock.start('one')
            self.assertTrue(started.wait(1))
            self.mock.start('one')
            self.assertEqual(run.call_count, 1)

    def test_active_cancel_is_confirmed_by_worker_and_completed_task_stays_completed(self):
        self.mock.delay = 1
        with patch.object(module, 'urlopen', return_value=Reply({'health_advice_request_id': 'running', 'session_package': {}})):
            self.mock.start('running')
            status, response = self.mock.cancel('running')
            self.assertEqual((status, response['status']), (202, 'cancelling'))
            deadline = time.monotonic() + 2
            while self.mock.get('running')['status'] != 'cancelled' and time.monotonic() < deadline:
                time.sleep(0.005)
            self.assertEqual(self.mock.get('running')['status'], 'cancelled')
        self.mock.db.execute("INSERT INTO jobs(id,status) VALUES ('done','completed')")
        self.mock.db.commit()
        self.assertEqual(self.mock.cancel('done')[1]['status'], 'completed')

    def test_callback_retries_same_status_without_reanalysis(self):
        self.mock.db.execute("INSERT INTO jobs(id,status) VALUES ('result','completed')")
        self.mock.db.commit()
        with patch.object(module, 'urlopen', side_effect=[OSError('offline'), OSError('offline'), Reply({'health_advice_request_id': 'result'})]) as send:
            self.mock.notify('result')
            self.assertEqual(send.call_count, 3)
            payloads = [json.loads(call.args[0].data) for call in send.call_args_list]
            self.assertTrue(all(p == {'health_advice_request_id': 'result', 'status': 'completed'} for p in payloads))
        self.assertEqual(self.mock.get('result')['attempts'], 3)
        self.assertEqual(self.mock.get('result')['notified'], 1)

    def test_unconfirmed_completion_survives_restart_and_is_resent_without_analysis(self):
        self.mock.db.execute("INSERT INTO jobs(id,status) VALUES ('result','completed')")
        self.mock.db.commit()
        with patch.object(module, 'urlopen', side_effect=OSError('offline')):
            self.mock.notify('result')
        self.assertEqual(self.mock.get('result')['status'], 'completed')
        self.assertEqual(self.mock.get('result')['notified'], 0)
        self.mock.db.close()
        self.mock = module.MockAdvice(self.database, 'http://127.0.0.1:1', 0, 'completed', retry_delays=(0, 0))
        self.mock.notify_later = self.notifications.append
        self.mock.resume_notifications()
        self.assertIn('result', self.notifications)
        self.assertEqual(self.mock.get('result')['status'], 'completed')

    def test_restart_resolves_cancelling_as_cancelled_and_never_runs_previous_processing_again(self):
        self.mock.db.executemany('INSERT INTO jobs(id,status) VALUES (?,?)', [('cancel', 'cancelling'), ('running', 'processing')])
        self.mock.db.commit()
        self.mock.db.close()
        self.mock = module.MockAdvice(self.database, 'http://127.0.0.1:1', 0, 'completed', retry_delays=(0, 0))
        self.mock.notify_later = self.notifications.append
        self.assertEqual(self.mock.get('cancel')['status'], 'cancelled')
        self.assertEqual(self.mock.get('running')['status'], 'failed')
        with patch.object(self.mock, 'run') as run:
            self.mock.start('running')
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
