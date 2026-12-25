"""Visual-only loopback trial server for a single workstation."""

import argparse
import base64
import json
import os
import secrets
import shutil
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MOCHI = ROOT / "mochi_zh"
MODELS = Path(os.environ.get("MOCHI_MODELS", MOCHI / "models"))
WASM = MOCHI / "collector/node_modules/@mediapipe/tasks-vision/wasm"
SIZE = 96 * 96
STATIC = {
    "/": (HERE / "index.html", "text/html; charset=utf-8"),
    "/app.js": (HERE / "app.js", "text/javascript; charset=utf-8"),
    "/style.css": (HERE / "style.css", "text/css; charset=utf-8"),
    "/vision.js": (WASM / "vision_wasm_internal.js", "text/javascript; charset=utf-8"),
    "/vision.wasm": (WASM / "vision_wasm_internal.wasm", "application/wasm"),
    "/face.task": (MODELS / "face_landmarker.task", "application/octet-stream"),
}
CSP = (
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval' blob:; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; "
    "media-src 'self' blob:; font-src 'self' data:; worker-src 'self' blob:; "
    "connect-src 'self' blob:; object-src 'none'; form-action 'none'; base-uri 'none'"
)


def notice():
    return "\n\n".join(
        [
            (
                "默词 · 仅供个人学习及非商业研究。仅提交本人同意处理的口型。\n"
                "识别在本服务内完成，不使用麦克风，不保存请求内容。\n"
                "演示片段取自 Jian Zhou, An Audio-Visual Whisper Database in Chinese, "
                "https://doi.org/10.5281/zenodo.17424107 (CC BY 4.0, "
                "https://creativecommons.org/licenses/by/4.0/)。\n"
                "Mwq / normal / 126 为正常发声视频，仅保留嘴部灰度画面并对齐至每秒 25 帧。"
            ),
            (MOCHI / "NOTICE.md").read_text(encoding="utf-8"),
            (MOCHI / "CNVSRC-LICENSE.txt").read_text(encoding="utf-8"),
            "MediaPipe Tasks Vision / Face Landmarker",
            (MOCHI / "Apache-2.0.txt").read_text(encoding="utf-8"),
        ]
    ).encode()


def embedded_wasm():
    """Read the same MediaPipe binaries bundled in the offline recorder, without npm."""
    missing = [
        (key, i)
        for i, key in enumerate(("/vision.js", "/vision.wasm"))
        if not STATIC[key][0].is_file()
    ]
    if not missing:
        return {}
    offline = HERE / "offline" / "Mochi-Capture.html"
    if not offline.is_file():
        offline = MOCHI / "Mochi-Silent.html"
    source = offline.read_bytes()
    result = {}
    for key, i in missing:
        tag = f'<script id="bin{i}" type="application/octet-stream">'.encode()
        start = source.index(tag) + len(tag)
        result[key] = base64.b64decode(
            source[start : source.index(b"</script>", start)], validate=True
        )
    return result


def make_handler():
    sys.path.insert(0, str(MOCHI))
    from run import configure_inference

    configure_inference(1)
    import numpy as np
    from mochi.phrase import PhraseBank
    from mochi.recognize import Reader
    from mochi.video import read_crops

    from mochi.resources import check

    check(MODELS)
    runtime = embedded_wasm()
    reader = Reader(MODELS)
    phrases = (MOCHI / "phrases.txt").read_text(encoding="utf-8-sig").splitlines()
    bank = PhraseBank(reader.net, phrases)
    sample = read_crops(HERE / "demo/Mwq_126.avi").tobytes()
    token = secrets.token_urlsafe(32)
    guard = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 25

        def log_message(self, *args):
            pass

        def headers_for(self, status, mime, length):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header(
                "Permissions-Policy", "camera=(self), microphone=(), geolocation=()"
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()

        def respond(self, obj, status=200, mime="application/json; charset=utf-8"):
            data = (
                obj
                if isinstance(obj, bytes)
                else json.dumps(obj, ensure_ascii=False).encode()
            )
            self.headers_for(status, mime, len(data))
            if getattr(self, "command", None) != "HEAD":
                self.wfile.write(data)

        def send_error(self, code, message=None, explain=None):
            self.close_connection = True
            self.respond({"error": "请求无效或不支持。"}, code)

        def local_request(self):
            ports = {
                f"{host}:{self.server.server_port}"
                for host in ("127.0.0.1", "localhost")
            }
            host = self.headers.get("Host")
            return host in ports and self.headers.get("Origin") in (
                None,
                f"http://{host}",
            )

        def do_GET(self):
            if not self.local_request():
                return self.respond({"error": "请使用本机地址。"}, 403)
            path = self.path.partition("?")[0]
            if path == "/config":
                return self.respond({"phrases": phrases, "token": token})
            if path == "/sample.gray":
                return self.respond(sample, mime="application/octet-stream")
            if path == "/notice":
                return self.respond(notice(), mime="text/plain; charset=utf-8")
            if path not in STATIC:
                return self.respond({"error": "没有这个资源。"}, 404)
            src, mime = STATIC[path]
            if path in runtime:
                return self.respond(runtime[path], mime=mime)
            if not src.is_file():
                return self.respond({"error": "资源尚未就绪。"}, 404)
            with src.open("rb") as f:
                self.headers_for(200, mime, os.fstat(f.fileno()).st_size)
                if self.command != "HEAD":
                    shutil.copyfileobj(f, self.wfile)

        do_HEAD = do_GET

        def do_POST(self):
            if not self.local_request():
                return self.respond({"error": "请使用本机地址。"}, 403)
            lengths = self.headers.get_all("Content-Length", [])
            if (
                "Transfer-Encoding" in self.headers
                or len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
                or len(lengths[0]) > 10
            ):
                return self.respond({"error": "请求长度无效。"}, 400)
            n = int(lengths[0])
            # Consume bounded, slightly oversized uploads before reporting an error
            # to avoid racing a client that is still writing to the socket.
            if n > 2 * 1024 * 1024:
                return self.respond({"error": "片段太长，请缩短后重试。"}, 413)
            try:
                data = self.rfile.read(n)
            except TimeoutError:
                return self.respond({"error": "上传超时，请重试。"}, 408)
            if len(data) != n:
                return self.respond({"error": "片段不完整，请重试。"}, 400)
            if self.path not in ("/api/free", "/api/known"):
                return self.respond({"error": "没有这个接口。"}, 404)
            if self.headers.get("Sec-Fetch-Site") in {
                "cross-site",
                "same-site",
            } or not secrets.compare_digest(
                self.headers.get("X-Mochi", "").encode(), token.encode()
            ):
                return self.respond({"error": "页面已过期，请刷新重试。"}, 403)
            if self.headers.get_content_type() != "application/octet-stream":
                return self.respond({"error": "仅接受灰度画面。"}, 415)
            if n > 176 * SIZE:
                return self.respond({"error": "片段太长，请缩短后重试。"}, 413)
            if n < 6 * SIZE or n % SIZE:
                return self.respond({"error": "画面太少或帧大小无效。"}, 400)
            frames = np.frombuffer(data, dtype=np.uint8).reshape(-1, 96, 96)
            if np.all(frames == frames[0]) or np.max(np.ptp(frames, axis=(1, 2))) < 3:
                return self.respond({"error": "画面静止或过暗，请重新采集。"}, 422)
            if not guard.acquire(timeout=10):
                return self.respond({"error": "正在识别，请稍后重试。"}, 503)
            try:
                hidden = reader.features(frames)
                result = reader.recognize(
                    hidden, bank if self.path == "/api/known" else None
                )
            except (ValueError, RuntimeError, ArithmeticError, IndexError, MemoryError):
                return self.respond({"error": "本次识别失败，请重新采集。"}, 422)
            finally:
                guard.release()
            self.respond({"supported": "", **result, "frames": len(frames)})

    return Handler


def open_browser(url):
    try:
        if webbrowser.open(url):
            return
    except (webbrowser.Error, OSError):
        pass
    print(f"未能自动打开默认浏览器，请手动访问 {url}", flush=True)


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--port", type=int, default=3000)
    arg.add_argument("--open", action="store_true", help="启动后打开默认浏览器")
    args = arg.parse_args()
    sys.dont_write_bytecode = True
    with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler()) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(f"默词已就绪，请用 Edge 或 Chrome 打开 {url}", flush=True)
        if args.open:
            threading.Thread(target=open_browser, args=(url,), daemon=True).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
