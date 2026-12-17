"""Local handoff test double. No model, diagnosis, health advice or report is generated."""
import argparse
import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlparse
from urllib.request import Request, urlopen


class MockAdvice:
    def __init__(self, database, node_url, delay, outcome, retry_delays=(10, 30)):
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(database, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, status TEXT NOT NULL, error_json TEXT, notified INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0)")
        self.db.execute("UPDATE jobs SET status='cancelled',notified=0 WHERE status='cancelling'")
        self.db.execute("UPDATE jobs SET status='failed',error_json=?,notified=0 WHERE status='processing'", (json.dumps({'code': 'analysis_failed', 'message': '交接測試服務重啟，模擬分析已中斷。'}, ensure_ascii=False),))
        self.db.commit()
        self.lock = threading.RLock()
        self.workers = {}
        self.notifying = set()
        self.node_url = node_url.rstrip('/')
        self.delay, self.outcome, self.retry_delays = delay, outcome, retry_delays

    def get(self, request_id):
        with self.lock:
            return self.db.execute('SELECT * FROM jobs WHERE id=?', (request_id,)).fetchone()

    def start(self, request_id):
        with self.lock:
            row = self.get(request_id)
            if row is None:
                self.db.execute("INSERT INTO jobs(id,status) VALUES (?,'processing')", (request_id,))
                self.db.commit()
                event = threading.Event()
                self.workers[request_id] = event
                threading.Thread(target=self.run, args=(request_id, event), daemon=True).start()
            elif row['status'] in ('cancelled', 'completed', 'failed'):
                self.notify_later(request_id)
        return {'health_advice_request_id': request_id}

    def cancel(self, request_id):
        with self.lock:
            row = self.get(request_id)
            if row is None:
                # Durable cancellation tombstone: a late start cannot restart this ID.
                self.db.execute("INSERT INTO jobs(id,status) VALUES (?,'cancelled')", (request_id,))
                self.db.commit()
                status = 'cancelled'
            elif row['status'] in ('completed', 'cancelled'):
                status = row['status']
            elif row['status'] == 'failed':
                self.notify_later(request_id)
                return 409, {'error': {'code': 'analysis_already_failed', 'message': '測試分析已失敗，將重新回報原狀態。'}}
            else:
                status = 'cancelling'
                self.db.execute("UPDATE jobs SET status='cancelling' WHERE id=?", (request_id,))
                self.db.commit()
                if request_id in self.workers:
                    self.workers[request_id].set()
                else:
                    status = 'cancelled'
                    self.db.execute("UPDATE jobs SET status='cancelled',notified=0 WHERE id=?", (request_id,))
                    self.db.commit()
            if status in ('completed', 'cancelled'):
                self.notify_later(request_id)
            return (202 if status == 'cancelling' else 200), {'health_advice_request_id': request_id, 'status': status}

    def run(self, request_id, event):
        failure = None
        try:
            if not event.is_set():
                with urlopen(self.node_url + '/api/health-advice-requests/' + quote(request_id, safe=''), timeout=10) as response:
                    snapshot = json.load(response)
                if snapshot.get('health_advice_request_id') != request_id or 'session_package' not in snapshot:
                    raise ValueError('Invalid fixed snapshot response')
            event.wait(self.delay)
            if self.outcome == 'failed':
                failure = {'code': 'analysis_failed', 'message': '交接測試：模擬健康建議分析失敗。'}
        except Exception:
            failure = {'code': 'analysis_failed', 'message': '交接測試：無法讀取固定資料包。'}
        with self.lock:
            row = self.get(request_id)
            status = 'cancelled' if row['status'] == 'cancelling' else ('failed' if failure else 'completed')
            if row['status'] not in ('completed', 'cancelled', 'failed'):
                self.db.execute('UPDATE jobs SET status=?,error_json=?,notified=0 WHERE id=?', (status, json.dumps(failure, ensure_ascii=False) if status == 'failed' else None, request_id))
                self.db.commit()
            self.workers.pop(request_id, None)
        self.notify_later(request_id)

    def notify_later(self, request_id):
        with self.lock:
            if request_id in self.notifying:
                return
            self.notifying.add(request_id)
        threading.Thread(target=self.notify, args=(request_id,), daemon=True).start()

    def notify(self, request_id):
        try:
            for attempt, wait in enumerate((0, *self.retry_delays)):
                if wait:
                    threading.Event().wait(wait)
                row = self.get(request_id)
                if row is None or row['status'] not in ('completed', 'cancelled', 'failed'):
                    return
                payload = {'health_advice_request_id': request_id, 'status': row['status']}
                if row['status'] == 'failed':
                    payload['error'] = json.loads(row['error_json'])
                with self.lock:
                    self.db.execute('UPDATE jobs SET attempts=attempts+1 WHERE id=?', (request_id,))
                    self.db.commit()
                try:
                    req = Request(self.node_url + '/api/health-advice-requests/' + quote(request_id, safe='') + '/status', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}, method='POST')
                    with urlopen(req, timeout=10) as response:
                        ack = json.load(response)
                        if response.status != 200 or ack != {'health_advice_request_id': request_id}:
                            raise ValueError('Invalid status acknowledgement')
                    with self.lock:
                        self.db.execute('UPDATE jobs SET notified=1 WHERE id=?', (request_id,))
                        self.db.commit()
                    return
                except Exception as error:
                    print(f'Mock callback unconfirmed ({attempt + 1}/3): {type(error).__name__}', flush=True)
        finally:
            with self.lock:
                self.notifying.discard(request_id)

    def resume_notifications(self):
        with self.lock:
            ids = [row['id'] for row in self.db.execute("SELECT id FROM jobs WHERE notified=0 AND status IN ('completed','cancelled','failed')")]
        for request_id in ids:
            self.notify_later(request_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8767)
    parser.add_argument('--node-url', default='http://127.0.0.1:8766')
    parser.add_argument('--database', default=str(Path(__file__).resolve().parents[1] / 'data/mock-health-advice.sqlite'))
    parser.add_argument('--delay', type=float, default=3)
    parser.add_argument('--outcome', choices=['completed', 'failed'], default='completed')
    args = parser.parse_args()
    url = urlparse(args.node_url)
    if url.scheme != 'http' or url.hostname not in ('localhost', '127.0.0.1', '::1') or url.username or url.password or url.query or url.fragment or url.path not in ('', '/'):
        parser.error('--node-url must be a loopback HTTP origin')
    if args.delay < 0:
        parser.error('--delay must be nonnegative')
    mock = MockAdvice(args.database, args.node_url, args.delay, args.outcome)

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, payload):
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 <= length <= 65536:
                    return self.send_json(413, {'error': {'message': 'Request too large'}})
                body = self.rfile.read(length)
                path = self.path.split('?', 1)[0]
                if path == '/api/health-advice-requests':
                    payload = json.loads(body)
                    if not isinstance(payload, dict) or set(payload) != {'health_advice_request_id'} or not isinstance(payload['health_advice_request_id'], str) or not payload['health_advice_request_id']:
                        raise ValueError('Invalid request ID')
                    return self.send_json(202, mock.start(payload['health_advice_request_id']))
                prefix = '/api/health-advice-requests/'
                if path.startswith(prefix) and path.endswith('/cancel'):
                    if body:
                        raise ValueError('Cancellation body must be empty')
                    request_id = unquote(path[len(prefix):-len('/cancel')])
                    if not request_id:
                        raise ValueError('Missing request ID')
                    status, payload = mock.cancel(request_id)
                    return self.send_json(status, payload)
                self.send_json(404, {'error': {'message': 'Not found'}})
            except (ValueError, TypeError):
                self.send_json(400, {'error': {'message': 'Invalid request'}})

    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(json.dumps({'mock': True, 'url': f'http://127.0.0.1:{server.server_port}', 'note': 'Handoff test only; no health advice or report is generated'}), flush=True)
    mock.resume_notifications()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
