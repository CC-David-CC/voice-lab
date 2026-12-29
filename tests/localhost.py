"""Test the loopback editor without loading a model or any user project."""
from http.client import HTTPConnection
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import serve


def request(srv, host, origin=None, key=''):
    client = HTTPConnection(*srv.server_address, timeout=4)
    headers = {'Host': host}
    if origin is None:
        client.request('GET', '/', headers=headers)
    else:
        headers.update({'Origin': 'http://' + origin, 'X-Voice-Lab': key,
                        'Content-Type': 'application/json'})
        client.request('POST', '/audition', '{"brief":"A new voice"}', headers)
    response = client.getresponse()
    body = response.read().decode()
    client.close()
    return response.status, body


with tempfile.TemporaryDirectory() as directory, patch.object(serve, 'try_voice', return_value={}) as worker:
    root = Path(directory)
    (root/'Author.html').write_text('Editor <meta content="OFFLINE_TOKEN">')
    (root/'Start Here.html').write_text('Listening room')
    with serve.make_server(root, {'passage_runtime': 'unused'}) as srv:
        assert srv.server_address[0] == '127.0.0.1'
        port = srv.server_port
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            for host in [srv.authority, f'localhost:{port}']:
                status, body = request(srv, host)
                assert status == 200 and body.startswith('Editor ')
                token = body.split('"')[1]
                assert token and token != 'OFFLINE_TOKEN'
                assert request(srv, host, host, token)[0] == 200
                assert request(srv, host, host)[0] == 403
            assert request(srv, f'localhost:{port}', srv.authority, token)[0] == 403
            assert request(srv, f'outside.invalid:{port}')[0] == 403
            assert request(srv, f'localhost:{port + 1}')[0] == 403
            assert worker.call_count == 2
        finally:
            srv.shutdown()
            thread.join()
    with serve.make_server(root, port=port) as same:
        assert same.server_port == port
print('PASS loopback binding, stable port, editor homepage, host and origin checks')
