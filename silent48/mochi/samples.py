"""Read only the explicitly listed grayscale frames. No archive extraction."""

import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from .adapt import Residual
from .holdout import Holdout
from .personal import calibrate, validated_text


def read_set(path):
    if not Path(path).is_file() or Path(path).stat().st_size > 64 * 1024**2:
        raise ValueError("请选择小于 64 MB 的本地无声样本包")
    try:
        with zipfile.ZipFile(path) as archive:
            return _parse(archive)
    except (
        zipfile.BadZipFile,
        OSError,
        RuntimeError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
    ) as exc:
        raise ValueError("样本包无效或损坏") from exc


def _parse(archive):
    files = archive.infolist()
    names = {f.filename for f in files}
    if len(files) != len(names) or not 2 <= len(files) <= 65 or "manifest.json" not in names:
        raise ValueError("样本清单缺失或重复")
    if any(
        f.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED) or f.flag_bits & 1
        for f in files
    ):
        raise ValueError("样本压缩格式无效")
    if archive.getinfo("manifest.json").file_size > 65536:
        raise ValueError("样本清单过大")
    meta = json.loads(archive.read("manifest.json"))
    if (meta.get("format"), meta.get("fps"), meta.get("width"), meta.get("height")) != (
        "mochi-gray-1",
        25,
        96,
        96,
    ):
        raise ValueError("样本格式或帧率无效")
    entries = meta.get("records")
    if not isinstance(entries, list) or len(entries) + 1 != len(files):
        raise ValueError("样本数量与清单不一致")
    used = set()
    fingerprints = set()
    parts = {"train": [], "valid": [], "test": []}
    for i, rec in enumerate(entries, 1):
        name = f"{i:03d}.gray"
        if rec.get("file") != name or name not in names:
            raise ValueError("样本编号不一致")
        n = rec.get("frames")
        if type(n) is not int or not 6 <= n <= 176 or archive.getinfo(name).file_size != n * 9216:
            raise ValueError("帧数与画面不匹配")
        group = rec.get("part")
        if group not in parts:
            raise ValueError("未知分组")
        text = validated_text(rec.get("text", ""))
        if len(text) > 64 or len(text) > n:
            raise ValueError("原句长度与画面不符")
        data = archive.read(name)
        key = hashlib.sha256(data).digest()
        if text in used or key in fingerprints:
            raise ValueError("原句或画面在样本包内重复")
        used.add(text)
        fingerprints.add(key)
        pixels = np.frombuffer(data, np.uint8).reshape(n, 96, 96)
        if np.array_equal(pixels, np.broadcast_to(pixels[:1], pixels.shape)):
            raise ValueError("检测到静止画面，请重新录制")
        parts[group].append((pixels, text))
    if not parts["test"]:
        raise ValueError("缺少独立测试句")
    return parts


def evaluate_bundle(reader, path, out=None, epochs=5, beam=6, progress=None):
    """Fit only on train, select on valid, judge unseen clips after decoding."""
    if out and Path(out).exists():
        raise ValueError("输出路径已存在，请使用新文件名")
    if reader.adapter is not None:
        raise ValueError("请从未校准的基础模型开始本轮比较")
    groups = read_set(path)
    total = sum(map(len, groups.values()))
    index = 0

    def encode(part):
        nonlocal index
        result = []
        for frames, text in groups[part]:
            h = reader.features(frames)[0].cpu()
            result.append((h, text))
            index += 1
            if progress:
                progress(f"已提取视觉特征 {index} / {total}")
        return result

    result = {
        "learning": len(groups["train"]),
        "validation": len(groups["valid"]),
        "calibrated": False,
        "file_saved": False,
    }
    test = encode("test")
    with tempfile.TemporaryDirectory() as folder:
        model = Path(folder) / "trial.pt"
        train, valid = [], []
        if groups["train"] and groups["valid"]:
            train, valid = encode("train"), encode("valid")
            log = calibrate(reader.net, train, valid, model, epochs=epochs)
            result["validation_direct"] = {
                "base": log["base"]["cer"],
                "best": log["best"]["cer"],
                "epoch": log["chosen"],
            }
            if log["saved"]:
                reader.adapter = Residual.load(model, reader.net.device)
                result["calibrated"] = True
        board = Holdout()
        for h, ref in test:
            prediction = reader.recognize(h[None].to(reader.net.device), beam=beam)
            board.add(reader, h, ref, prediction, beam, train + valid)
        result["test"] = board.report()
        if out and result["calibrated"]:
            path = Path(out)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as dst:
                dst.write(model.read_bytes())
            result["file_saved"] = True
    return result
