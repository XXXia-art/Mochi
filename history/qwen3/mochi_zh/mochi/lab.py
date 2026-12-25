"""Local capture and calibration. Only loopback requests with a per-process token."""

import json
import secrets
import struct
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from .adapt import Residual
from .face import Tracker
from .holdout import Holdout, fingerprint
from .personal import calibrate, direct_errors, validated_text
from .phrase import PhraseBank
from .resources import ROOT

MAX_BODY = 20 * 1024 * 1024


def unpack_frames(raw):
    if len(raw) < 12:
        raise ValueError("没有画面")
    a = memoryview(raw)
    offsets = []
    p = 0
    while p < len(a):
        if p + 8 > len(a) or len(offsets) >= 260:
            raise ValueError("视频长度无效")
        ts, size = struct.unpack_from("<II", a, p)
        if not 100 <= size <= 1024 * 1024 or p + 8 + size > len(a):
            raise ValueError("画面不完整")
        if offsets and (ts <= offsets[-1][0] or ts - offsets[-1][0] > 320):
            raise ValueError("采集不连续，请关闭占用摄像头的其他程序后重试")
        if ts > 12000:
            raise ValueError("采集过长")
        offsets.append((ts, p + 8, size))
        p += 8 + size
    times = np.array([v[0] for v in offsets])
    if len(times) < 6 or times[-1] - times[0] < 350:
        raise ValueError("请完整做一次口型")

    def frames():
        last = None
        for ts in np.arange(times[0], times[-1] + 1, 40):
            i = int(np.argmin(np.abs(times - ts)))
            if last != i:
                _, j, n = offsets[i]
                img = cv2.imdecode(np.frombuffer(a[j : j + n], np.uint8), cv2.IMREAD_COLOR)
                if img is None or max(img.shape[:2]) > 960:
                    raise ValueError("无效的摄像头画面")
                last = i
            yield img

    return frames()


class Session:
    def __init__(self, reader, beam, epochs=5, corrector=None):
        self.epochs = epochs
        self.corrector = corrector
        self.reader = reader
        self.beam = beam
        self.starting = reader.adapter
        self.reset()

    def reset(self):
        self.train = []
        self.valid = []
        self.latest = None
        self.file = None
        self.reader.adapter = self.starting
        self.exam = Holdout()
        self.fitted = False
        return self.progress()

    def progress(self):
        return {
            "epochs": self.epochs,
            "local_correction": self.corrector is not None,
            "test": self.exam.report(),
            "fitted": self.fitted,
            "train": len(self.train),
            "valid": len(self.valid),
            "download": self.file is not None,
            "active": self.reader.adapter is not None,
        }

    def capture(self, data):
        self.latest = None
        if len(data) < 4:
            raise ValueError("缺少视频")
        n = struct.unpack_from("<I", data)[0]
        if n > 65536 or 4 + n > len(data):
            raise ValueError("口令列表过大")
        phrases = json.loads(data[4 : 4 + n].decode("utf8"))
        if (
            not isinstance(phrases, list)
            or len(phrases) > 256
            or not all(isinstance(s, str) for s in phrases)
        ):
            raise ValueError("口令列表无效")
        bank = PhraseBank(self.reader.net, phrases) if phrases else None
        with Tracker(self.reader.folder) as detector:
            crops, q = detector.crop(unpack_frames(data[4 + n :]), 25.0)
        hidden = self.reader.features(crops)
        result = self.reader.recognize(hidden, bank, self.beam)
        self.latest = (secrets.token_urlsafe(16), hidden[0].cpu(), result)
        response = dict(**result, **q, frames=len(crops), sample=self.latest[0])
        if self.corrector is not None and bank is None and result["text"]:
            try:
                correction = self.corrector.apply(result)
                response["suggestion"] = correction["after"]
                response["selected"] = correction["selected"]
            except (RuntimeError, ValueError, OSError):
                response["correction_failed"] = True
        return response

    def add(self, body):
        if self.latest is None or body.get("sample") != self.latest[0]:
            raise ValueError("请重新采集，当前片段已失效")
        text = validated_text(body.get("text", ""))
        if len(text) > 64:
            raise ValueError("每段最多标注 64 个汉字")
        if len(text) > len(self.latest[1]):
            raise ValueError("标注比画面长，请确认原句")
        if body.get("part") == "test":
            info = self.exam.add(
                self.reader,
                self.latest[1],
                text,
                self.latest[2],
                self.beam,
                self.train + self.valid,
            )
            self.latest = None
            return dict(**self.progress(), comparison=info)
        if self.exam.total:
            raise ValueError("本轮已开始独立测试，已锁定学习集。请清空后开始新一轮")
        if body.get("part") not in ("train", "valid"):
            raise ValueError("请选择样本用途")
        dest, other = (
            (self.train, self.valid) if body["part"] == "train" else (self.valid, self.train)
        )
        if text in {y for x, y in other}:
            raise ValueError("验证句和学习句必须不同，请换一句")
        if len(self.train) + len(self.valid) >= 300:
            raise ValueError("本次实验已达样本上限，请先校准")
        if fingerprint(self.latest[1]) in {fingerprint(x) for x, y in self.train + self.valid}:
            raise ValueError("这段画面已使用过，请重新录制")
        self.fitted = False
        dest.append((self.latest[1], text))
        self.latest = None
        return self.progress()

    def fit(self):
        if self.exam.total:
            raise ValueError("本轮已经开始独立测试，请清空后再校准")
        self.latest = None
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "personal.pt"
            log = calibrate(self.reader.net, self.train, self.valid, out, epochs=self.epochs)
            if self.reader.adapter is not None:
                current = direct_errors(self.reader.net, self.valid, self.reader.adapter)
                log["previous"] = current
                if current["errors"] <= log["best"]["errors"]:
                    log["saved"] = False
                    log["kept_previous"] = True
            if log["saved"]:
                self.reader.adapter = Residual.load(out, self.reader.net.device)
                self.file = out.read_bytes()
        self.fitted = True
        return dict(**self.progress(), report=log)


def serve(reader, port, beam, epochs=5, corrector=None):
    token = secrets.token_urlsafe(30)
    state = Session(reader, beam, epochs, corrector=corrector)
    page = (
        (ROOT / "lab.html")
        .read_text(encoding="utf8")
        .replace("__TOKEN__", token)
        .replace(
            "__PHRASES__",
            (ROOT / "phrases.txt")
            .read_text(encoding="utf8")
            .strip()
            .replace("&", "&amp;")
            .replace("<", "&lt;"),
        )
    )
    page = page.replace(
        "__PRACTICE__",
        json.dumps(json.loads((ROOT / "practice.json").read_text(encoding="utf-8"))).replace(
            "<", r"\u003c"
        ),
    )
    if not 1 <= port <= 65535:
        raise ValueError("端口范围为 1 到 65535")
    guard = threading.Lock()
    host = f"127.0.0.1:{port}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, data, content="application/json; charset=utf-8", code=200):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Type", content)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Permissions-Policy", "camera=(self), microphone=()")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get("Host") != host or self.path != "/":
                return self.send_error(404)
            self.reply(page.encode(), "text/html; charset=utf-8")

        def do_POST(self):
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get("X-Mochi") != token
            ):
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= MAX_BODY:
                    return self.send_error(413)
                content = self.rfile.read(length)
                with guard:
                    if self.path == "/clip":
                        result = state.capture(content)
                    elif self.path == "/add":
                        result = state.add(json.loads(content))
                    elif self.path == "/status":
                        result = state.progress()
                    elif self.path == "/fit":
                        result = state.fit()
                    elif self.path == "/clear":
                        result = state.reset()
                    elif self.path == "/export" and state.file:
                        return self.reply(state.file, "application/octet-stream")
                    else:
                        return self.send_error(404)
                self.reply(result)
            except (
                ValueError,
                RuntimeError,
                cv2.error,
                KeyError,
                TypeError,
                AttributeError,
                OSError,
            ) as e:
                self.reply({"error": str(e)}, code=400)

    # Pending TCP connections must not block other tabs. Serialize state changes.
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(
            "请在此电脑的浏览器打开 http://" + host + "/  按 Ctrl+C 结束，样本不会写入磁盘。",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
