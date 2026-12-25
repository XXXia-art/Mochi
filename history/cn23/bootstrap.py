"""One command, isolated Python, no dataset downloads."""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run([str(PY), *map(str, args)], cwd=ROOT, check=True)


def install(build):
    if sys.version_info[:2] not in {(3, 11), (3, 12)} or sys.maxsize <= 2**32:
        raise SystemExit("请使用 64 位 Python 3.11 或 3.12。")
    if not PY.is_file():
        venv.EnvBuilder(with_pip=True).create(ENV)
    special = sys.platform == "darwin" or (
        sys.platform.startswith("linux") and platform.machine() in {"arm64", "aarch64"}
    )
    if special and build != "cpu":
        raise SystemExit("此平台请用 CPU 配置。")
    packages = ["torch==2.7.1", "torchvision==0.22.1", "torchaudio==2.7.1"]
    if not special:
        packages = [f"{pkg}+{build}" for pkg in packages] + [
            "--extra-index-url",
            f"https://download.pytorch.org/whl/{build}",
        ]
    req = ROOT / "requirements.txt"
    key = hashlib.sha256(req.read_bytes() + repr(packages).encode()).hexdigest()
    marker = ENV / "cn23-install"
    if not marker.is_file() or marker.read_text() != key:
        pip = [
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            "--only-binary=:all:",
            "--timeout",
            "100",
            "--retries",
            "4",
        ]
        run(*pip, *packages)
        run(*pip, "-r", req)
        run("-m", "pip", "check")
        marker.write_text(key)


def main():
    ap = argparse.ArgumentParser(description="默词研究版 · CNVSRC2023 环境与权重")
    ap.add_argument(
        "--build",
        choices=["cpu", "cu118", "cu126", "cu128"],
        default="cpu",
        help="选择 PyTorch 软件包，安装后校验使用 CPU",
    )
    ap.add_argument("--offline", action="store_true", help="只核验已有环境与模型")
    ap.add_argument(
        "--install-only", action="store_true", help="只创建环境，不拉取基线或模型"
    )
    a = ap.parse_args()
    if a.offline and a.install_only:
        ap.error("离线校验和安装选项不能并用")
    print("仅供个人学习及非商业比较研究，请阅读 NOTICE.md。", flush=True)
    if not a.offline:
        install(a.build)
    if a.install_only:
        return
    if not PY.exists():
        ap.error("请先在联网时安装环境")
    run("assets.py", *(["--check"] if a.offline else []))
    run("verify.py")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as err:
        sys.exit(err.returncode)
    except OSError as err:
        sys.exit(str(err))
