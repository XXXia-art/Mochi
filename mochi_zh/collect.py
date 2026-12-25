"""Optional localhost viewer for browsers that require a web origin for the camera."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class SinglePage(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path != "/":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.page)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "camera=(self), microphone=()")
        self.end_headers()
        self.wfile.write(self.server.page)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=17625)
    args = p.parse_args()
    data = Path(__file__).with_name("Mochi-Silent.html").read_bytes()
    with ThreadingHTTPServer(("127.0.0.1", args.port), SinglePage) as server:
        server.page = data
        server.host = f"127.0.0.1:{server.server_port}"
        print("请在此电脑的浏览器打开 http://" + server.host + "/   按 Ctrl+C 退出。", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
