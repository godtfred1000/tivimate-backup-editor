"""Synthetic local provider. No live subscription needed."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import xtream


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        q = parse_qs(urlsplit(self.path).query)
        if q.get('username') != ['demo'] or q.get('password') != ['a&b']:
            self.send_error(403)
            return
        data = {
            'get_live_categories': [dict(category_id='1', category_name='Sport')],
            'get_live_streams': [dict(stream_id=i, name=f'Test {i}', category_id=1,
                                      epg_channel_id=f'epg.{i}') for i in range(1, 53)]
        }[q['action'][0]]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


def start(handler):
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == '__main__':
    with start(Provider) as server:
        data = dict(server=f'http://127.0.0.1:{server.server_port}', user='demo',
                    password='a&b', allowHttp=True)
        rows = xtream.fetch_live(data)
        assert len(rows) == 52 and rows[0]['group'] == 'Sport'
        assert rows[0]['epg'] == 'epg.1'
        for changes in [dict(allowHttp=False), dict(server='file:///tmp'),
                        dict(server='https://user@example.invalid')]:
            try:
                xtream.fetch_live(data | changes)
            except ValueError:
                continue
            raise AssertionError('Invalid request accepted')
        server.shutdown()
    print('PASS: Xtream categories, live streams, escaping and URL checks')
