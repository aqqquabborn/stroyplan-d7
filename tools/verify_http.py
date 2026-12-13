"""Check real loopback HTTP responses. Run from the project root."""
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import Handler, ThreadingHTTPServer


def verify():
    model = json.loads((ROOT / 'data/project.json').read_text(encoding='utf-8'))
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f'http://127.0.0.1:{server.server_port}'
    checks = []

    def request(path, data=None, headers=None):
        raw = None if data is None else json.dumps(data, ensure_ascii=False).encode('utf-8')
        req = Request(base + path, data=raw,
                      headers=headers or ({'Content-Type': 'application/json'} if raw else {}))
        try:
            with urlopen(req, timeout=15) as response:
                return response.status, response.read()
        except HTTPError as error:
            return error.code, error.read()

    try:
        for path, expected in [('/', 200), ('/app.js', 200), ('/style.css', 200),
                               ('/api/project', 200), ('/missing', 404), ('/api/export', 404)]:
            status, body = request(path)
            assert status == expected, (path, status)
            checks.append({'check': path, 'status': status})

        custom = deepcopy(model)
        custom['deadline'] = 20
        custom['resources']['finish']['capacity'] = 2
        status, body = request('/api/calculate', {'model': custom, 'runs': 10})
        result = json.loads(body)
        assert status == 200 and result['model']['deadline'] == 20
        assert result['plan']['duration'] == result['baseline']['duration'] == 19
        checks.append({'check': 'custom capacity and deadline', 'status': status, 'duration': 19})

        long_model = deepcopy(model)
        for task in long_model['tasks']:
            task['name'] += ', "зона"\n' + 'Название работы на русском языке ' * 8
        payload = {'model': long_model, 'baseline_model': long_model, 'runs': 10, 'seed': 7}
        status, body = request('/api/calculate', payload)
        result = json.loads(body)
        assert status == 200 and result['plan']['duration'] == 20
        assert result['model'] == long_model
        checks.append({'check': 'long model calculation', 'status': status, 'tasks': 16})
        status, body = request('/api/csv', payload)
        rows = list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        assert status == 200 and len(rows) == 17
        assert rows[1][1] == long_model['tasks'][0]['name']
        assert float(rows[-1][3]) == result['plan']['tasks']['P']['finish']
        checks.append({'check': 'CSV UTF-8, quotes, multiline names', 'status': status, 'rows': 17})

        for change in [{'runs': 0}, {'options': {'delivery_delay': -1}}]:
            status, body = request('/api/calculate', payload | change)
            assert status == 400
            checks.append({'check': str(change), 'status': status})
        status, body = request('/api/calculate', payload,
                               {'Content-Type': 'application/json', 'Origin': 'https://example.invalid'})
        assert status == 403
        checks.append({'check': 'foreign origin', 'status': status})
        return checks
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


if __name__ == '__main__':
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
