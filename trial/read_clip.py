"""Read the single-clip capture ZIP without extracting files or sending data."""

import argparse
import json
import sys
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SIZE = 96 * 96


def read_clip(path):
    if path.stat().st_size > 2 * 1024**2:
        raise ValueError("单句 ZIP 过大。")
    with ZipFile(path) as z:
        if sorted(z.namelist()) != ["manifest.json", "mouth.gray"]:
            raise ValueError("请选择离线单句页导出的 mochi-mouth.zip。")
        if z.getinfo("manifest.json").file_size > 4096:
            raise ValueError("片段信息异常。")
        meta = json.loads(z.read("manifest.json"))
        if not isinstance(meta, dict):
            raise ValueError("缺少片段信息。")
        n = meta.get("frames")
        if (
            meta.get("format") != "mochi-single-1"
            or meta.get("width") != 96
            or meta.get("height") != 96
            or meta.get("fps") != 25
            or type(n) is not int
            or not 6 <= n <= 176
            or z.getinfo("mouth.gray").file_size != n * SIZE
        ):
            raise ValueError("嘴部片段规格无效。")
        raw = z.read("mouth.gray")
        if len(raw) != n * SIZE:
            raise ValueError("嘴部片段不完整。")
        return raw


def main():
    cli = argparse.ArgumentParser(description="在本机识别离线采集页导出的单个嘴部片段")
    cli.add_argument("clip", type=Path)
    args = cli.parse_args()
    raw = read_clip(args.clip)
    sys.path.insert(0, str(HERE.parent / "mochi_zh"))
    from run import configure_inference
    from mochi.resources import DEFAULT_MODELS, check

    check(DEFAULT_MODELS)
    configure_inference(1)
    import numpy as np
    from mochi.recognize import Reader

    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 96, 96)
    if np.all(frames == frames[0]) or np.max(np.ptp(frames, axis=(1, 2))) < 3:
        raise ValueError("画面静止或过暗，请重新采集。")
    reader = Reader(DEFAULT_MODELS)
    result = reader.recognize(reader.features(frames))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
