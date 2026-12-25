"""Optional loopback-only launcher, no third-party dependencies."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

root = Path(__file__).resolve().parent
path = root / "Mochi.html"
if not path.exists():
    path = root / "dist" / "Mochi.html"
page = path.read_bytes()


class LocalPage(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        if self.path != "/":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Permissions-Policy", "camera=(self), microphone=()")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 17623), LocalPage) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"请用 Chrome 或 Edge 访问 {url}  按 Ctrl+C 退出。", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
