"""Pinned artifacts. No scripts or arbitrary model code are downloaded."""

import hashlib
import os
import ssl
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS = Path(os.environ.get("MOCHI_MODELS", ROOT / "models"))
RELEASE = "b16f238d0df860da7e3b9834f959780b1d388f44"
VSR = "e5c4454016ba4eef9e586e77dd58e8981bb5c3e1"
FILES = {
    "cn25.pth": (
        f"https://huggingface.co/ReflectionL/CNVSRC2025Baseline/resolve/{RELEASE}/model_avg_cncvs_2_3_cnvsrc.pth",
        "577cd9558eea111683a406bc25d69c7161cdb79534c2273fc0d0f044c356231c",
        1137500697,
    ),
    "char_units.txt": (
        f"https://raw.githubusercontent.com/liu12366262626/CNVSRC2025/{VSR}/VSR/datamodule/char_units.txt",
        "635e12ebb5f7dcd60637a4f3c329cd543f1e0e34aa4a6d62ba87185c3666aae0",
        39105,
    ),
    "face_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
        3758596,
    ),
}


def valid(path):
    _, expected, length = FILES[path.name]
    if not path.is_file() or path.stat().st_size != length:
        return False
    sha = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 * 1024**2):
            sha.update(chunk)
    return sha.hexdigest() == expected


def check(folder):
    for name in FILES:
        if not valid(Path(folder) / name):
            raise ValueError(f"{name} 缺失或校验失败。请先运行 python run.py setup")


def setup(folder, progress=print):
    context = ssl.create_default_context()
    try:
        import certifi

        context.load_verify_locations(certifi.where())
    except ImportError:
        pass
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, digest, size) in FILES.items():
        dest = folder / name
        if valid(dest):
            progress(f"{name} 已通过校验")
            continue
        progress(f"下载 {name}，约 {size / 1e6:.1f} MB")
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            tmp = Path(f.name)
        try:
            sha = hashlib.sha256()
            count = 0
            with (
                urllib.request.urlopen(url, timeout=180, context=context) as r,
                tmp.open("wb") as f,
            ):
                while chunk := r.read(1024**2):
                    count += len(chunk)
                    if count > size:
                        raise ValueError(f"{name} 超出预期大小")
                    f.write(chunk)
                    sha.update(chunk)
                    if count % (100 * 1024**2) == 0:
                        progress(f"{count / size:.0%}")
            if count != size or sha.hexdigest() != digest:
                raise ValueError(f"{name} 校验失败")
            os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
