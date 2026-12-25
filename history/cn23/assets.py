"""Fetch one pinned upstream checkout, one VSR checkpoint and one face landmark model."""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = "https://github.com/DataoceanAI/CNVSRC2023Baseline.git"
COMMIT = "91f85db4dcb8f7036d662e1538ce7c8a9c8a7804"
BASE = ROOT / "vendor" / "CNVSRC2023Baseline"
MODELS = ROOT / "models"
MODEL_ID = "speechoceanadmin/CNVSRC2023Baseline"
CHECKPOINT = MODELS / "model_avg_last10_cncvs_4s_30s.pth"
FACE = MODELS / "face_landmarker.task"
FACE_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
TEMPLATE = BASE / "preparation" / "20words_mean_face.npy"
DIGESTS = {
    CHECKPOINT: (
        1009798600,
        "356e3f31cf49f10c78e181524c2920f16cea9aefa09ea86342fbd3d072a4788a",
    ),
    FACE: (3758596, "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
    TEMPLATE: (
        None,
        "dbf68b2044171e1160716df7c53e8bbfaa0ee8c61fb41171d04cb6092bb81422",
    ),
}


def check(target: Path, source: Path | None = None):
    size, sha = DIGESTS[target]
    source = source or target
    if not source.is_file():
        raise FileNotFoundError(f"缺少 {source}，请先运行 python bootstrap.py")
    if size and source.stat().st_size != size:
        raise ValueError(f"{source} 大小不符，应为 {size} 字节")
    with source.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != sha:
        raise ValueError(f"{source} 校验失败，未加载。请移走损坏文件并重新下载。")


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def check_repo(repo=BASE):
    if not (repo / ".git").is_dir():
        raise RuntimeError(f"缺少基线仓库 {repo}，请先运行 python bootstrap.py")
    if git("rev-parse", "HEAD", cwd=repo) != COMMIT:
        raise RuntimeError(f"请使用独立的 {COMMIT} 基线目录。未覆盖已有仓库。")
    if git("status", "--porcelain", "--untracked-files=no", cwd=repo):
        raise RuntimeError("基线有本地改动，请将已有仓库移至其他目录后重新安装。")
    check(TEMPLATE, repo / "preparation" / TEMPLATE.name)


def fetch_repo():
    if BASE.exists():
        return check_repo()
    BASE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BASE.parent) as tmp:
        new = Path(tmp) / "checkout"
        git("clone", "--depth", "1", "--no-recurse-submodules", URL, str(new))
        if git("rev-parse", "HEAD", cwd=new) != COMMIT:
            git("fetch", "--depth=1", "origin", COMMIT, cwd=new)
        git("checkout", "--detach", COMMIT, cwd=new)
        check_repo(new)
        new.rename(BASE)


def fetch_face():
    if FACE.exists():
        return check(FACE)
    import requests

    MODELS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODELS) as tmp:
        temp = Path(tmp) / FACE.name
        with requests.get(FACE_URL, stream=True, timeout=(15, 90)) as resp:
            resp.raise_for_status()
            with temp.open("wb") as f:
                for block in resp.iter_content(1024 * 1024):
                    f.write(block)
        check(FACE, temp)
        os.replace(temp, FACE)


def fetch_weights():
    if CHECKPOINT.exists():
        return check(CHECKPOINT)
    # This SDK validates branch names, not arbitrary commit references.
    # Pin the bytes independently; fail closed if master ever changes.
    from modelscope.hub.file_download import model_file_download

    MODELS.mkdir(exist_ok=True)
    local = model_file_download(
        model_id=MODEL_ID,
        file_path=CHECKPOINT.name,
        revision="master",
        local_dir=str(MODELS / ".mscache"),
    )
    if not local:
        raise RuntimeError("ModelScope 没有返回模型文件")
    src = Path(local)
    check(CHECKPOINT, src)
    # local_dir is a private staging folder on the same filesystem.
    if src.is_symlink() or src.parent.resolve() != (MODELS / ".mscache").resolve():
        with tempfile.TemporaryDirectory(dir=MODELS) as tmp:
            copy = Path(tmp) / CHECKPOINT.name
            shutil.copyfile(src, copy)
            check(CHECKPOINT, copy)
            os.replace(copy, CHECKPOINT)
    else:
        os.replace(src, CHECKPOINT)


def use_repo():
    check_repo()
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))


def main():
    p = argparse.ArgumentParser(
        description="拉取并校验 CNVSRC2023 基线、指定权重和 MediaPipe 定位器"
    )
    p.add_argument("--check", action="store_true", help="只校验本地文件，不联网")
    p.add_argument("--only", choices=("repo", "face", "weights"), help="只处理一项资源")
    a = p.parse_args()
    for name, download, validate in [
        ("repo", fetch_repo, check_repo),
        ("face", fetch_face, lambda: check(FACE)),
        ("weights", fetch_weights, lambda: check(CHECKPOINT)),
    ]:
        if a.only and name != a.only:
            continue
        print(f"正在处理 {name} …", flush=True)
        (validate if a.check else download)()
        print(f"{name} 校验通过", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
