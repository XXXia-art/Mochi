"""Start the original visual lab and open its verified loopback page."""

import argparse
import http.client
import os
import runpy
import socket
import struct
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"


def choose_port():
    for candidate in (17624, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind((HOST, candidate))
            except OSError:
                if candidate:
                    continue
                raise
            return probe.getsockname()[1]


def ready(port):
    # Direct HTTPConnection deliberately ignores system HTTP proxy settings.
    conn = http.client.HTTPConnection(HOST, port, timeout=1.5)
    try:
        conn.request("GET", "/")
        response = conn.getresponse()
        if response.status != 200 or response.getheader("Permissions-Policy") != "camera=(self), microphone=()":
            return False
        body = response.read(131072)
        return (
            "<title>默词 · 普通话唇读实验台</title>".encode("utf-8") in body
            and b"X-Mochi" in body and b"__TOKEN__" not in body
        )
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def open_when_ready(port, stopped):
    url = f"http://{HOST}:{port}/"
    while not stopped.wait(0.6):
        if ready(port) and not stopped.is_set():
            print(f"本机页面已就绪。若未弹出浏览器，请手动打开 {url}", flush=True)
            try:
                webbrowser.open(url, new=2)
            except (OSError, webbrowser.Error):
                print("请复制上方本机地址到浏览器。", flush=True)
            return


def main():
    parser = argparse.ArgumentParser(description="在此电脑启动默词并自动打开本机浏览器。")
    parser.add_argument("--offline", action="store_true", help="已完成安装时跳过准备步骤")
    parser.add_argument("--no-open", action="store_true", help="仅在终端显示本机地址")
    args = parser.parse_args()
    if sys.version_info[:2] not in ((3, 11), (3, 12)) or struct.calcsize("P") != 8:
        print("请用 64 位 Python 3.11 或 3.12 启动。", file=sys.stderr)
        return 2
    if not all((ROOT / f).is_file() for f in ("start.py", "run.py", "lab.html", "mochi/lab.py")):
        print("请完整解压 整个 Mochi 项目 后再启动。", file=sys.stderr)
        return 2
    os.chdir(ROOT)
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONUNBUFFERED"] = "1"
    sys.path.insert(0, str(ROOT))
    port = choose_port()
    stopped = threading.Event()
    if not args.no_open:
        threading.Thread(target=open_when_ready, args=(port, stopped), daemon=True).start()
    print("仅本机视觉识别。保持此窗口开启，按 Ctrl+C 结束。", flush=True)
    if not args.offline:
        print("首次需要联网，安装依赖和约 1.14 GB 模型。准备期间请稍候。", flush=True)
    # Same entry point and isolated installation as the tested visual release.
    sys.argv = ["start.py", "--port", str(port)]
    if args.offline:
        sys.argv.append("--offline")
    try:
        runpy.run_path(str(ROOT / "start.py"), run_name="__main__")
    finally:
        stopped.set()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
