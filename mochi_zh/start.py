"""Prepare an isolated CPU environment on first run and start the local lab."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

from run import DEFAULT_THREADS, thread_count

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOCK = VENV / "mochi-install-version"
TORCH = "2.7.1"


def run(*args):
    subprocess.run([str(PY), *map(str, args)], cwd=ROOT, check=True)


def bootstrap():
    if sys.version_info[:2] not in {(3, 11), (3, 12)}:
        raise SystemExit("请用 64 位 Python 3.11 或 3.12 运行。")
    if not PY.is_file():
        print("正在创建独立的 Python 环境…", flush=True)
        venv.EnvBuilder(with_pip=True).create(VENV)
    versions = hashlib.sha256(
        (ROOT / "requirements.txt").read_bytes() + TORCH.encode()
    ).hexdigest()
    if not LOCK.exists() or LOCK.read_text().strip() != versions:
        install = [
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            "--only-binary=:all:",
            "--retries",
            "4",
            "--timeout",
            "120",
        ]
        if sys.platform == "darwin":
            run(*install, "torch==" + TORCH)
        else:
            run(
                *install,
                "torch==" + TORCH + "+cpu",
                "--extra-index-url",
                "https://download.pytorch.org/whl/cpu",
            )
        run(*install, "-r", ROOT / "requirements.txt")
        run("-m", "pip", "check")
        LOCK.write_text(versions)


def main():
    parser = argparse.ArgumentParser(
        description="首次准备约需 4 GB 可用空间。请先阅读 NOTICE.md 的研究用途说明。"
    )
    parser.add_argument("--prepare-only", action="store_true", help="仅安装、下载并校验")
    parser.add_argument("--offline", action="store_true", help="跳过安装和下载")
    parser.add_argument("--port", type=int, default=17624)
    parser.add_argument("--threads", type=thread_count, default=DEFAULT_THREADS,
                        help="视觉模型的 CPU 计算线程数，默认 1")
    parser.add_argument("--adapter", type=Path, help="加载自己的个人校准文件")
    parser.add_argument("--samples", type=Path, help="使用采样页的 ZIP 进行个人校准及独立测试")
    parser.add_argument("--out", type=Path, help="仅与 --samples 搭配，指定新的个人校准文件")
    parser.add_argument("--epochs", type=int, choices=[5, 15], default=5, help="学习轮数上限")
    args = parser.parse_args()
    if args.samples and (args.adapter or args.prepare_only):
        parser.error("--samples 不能与 --adapter 或 --prepare-only 同时使用")
    if args.out and not args.samples:
        parser.error("--out 需要搭配 --samples")
    if not args.offline:
        print(
            "默词 · 普通话唇读实验台，仅供个人学习及非商业研究。使用条件见 NOTICE.md。",
            flush=True,
        )
        bootstrap()
        # The original browser prototype already ships the pinned face detector.
        # Reuse that verified file even when Google's download site is unreachable.
        from mochi.resources import DEFAULT_MODELS, valid

        included = ROOT.parent / "prototype" / "assets" / "face_landmarker.task"
        target = DEFAULT_MODELS / included.name
        if not target.exists() and valid(included):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(included, target)
        run("-u", "run.py", "setup")
    elif not PY.exists():
        raise SystemExit("还没有独立环境。请先运行 python start.py --prepare-only")
    if args.prepare_only:
        run("run.py", "check")
        return
    engine = ["-u", "run.py", "--threads", args.threads]
    if args.samples:
        opts = ["--out", args.out.resolve()] if args.out else []
        run(*engine, "samples", args.samples.resolve(), "--epochs", args.epochs, *opts)
        return
    opts = ["--adapter", args.adapter.resolve()] if args.adapter else []
    run(*engine, "lab", "--port", args.port, "--epochs", args.epochs, *opts)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
