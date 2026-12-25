"""Rebuild the training payload and launcher hashes, entirely offline."""

import argparse
import gzip
import hashlib
import io
from pathlib import Path
import tarfile
from zipfile import ZipFile, ZIP_STORED

from train import splits

HERE = Path(__file__).resolve().parent
WIN = HERE / "windows"
MAC = HERE / "mac"
SRC = HERE.parent / "mochi_zh"


def entries():
    paths = {n: HERE / n for n in ("train.py", "train.sh", "protocol.md", "README.md")}
    for n in (
        "run.py",
        "NOTICE.md",
        "CNVSRC-LICENSE.txt",
        "Apache-2.0.txt",
        "fflate-LICENSE.txt",
    ):
        paths["mochi_zh/" + n] = SRC / n
    for (
        mod
    ) in "__init__ adapt network recognize resources search support video".split():
        n = f"mochi/{mod}.py"
        paths["mochi_zh/" + n] = SRC / n
    for group, rows in splits(HERE / "sets").items():
        csv = f"sets/{group}.csv"
        paths[csv] = HERE / csv
        for row in rows:
            paths[row.path.relative_to(HERE).as_posix()] = row.path
    if sum(n.endswith(".avi") for n in paths) != 130:
        raise ValueError("公开样本集不完整")
    for name, path in paths.items():
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            raise ValueError(f"缺少文件或存在链接，停止打包。{name}")
        data = path.read_bytes()
        if path.suffix in {".md", ".py", ".sh", ".txt"}:
            data = data.replace(b"\r\n", b"\n")
        yield name, data


def build():
    tmp = io.BytesIO()
    with gzip.GzipFile(fileobj=tmp, mode="wb", compresslevel=2, mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for name, data in entries():
                info = tarfile.TarInfo(name)
                info.mode = 0o700 if name.endswith(".sh") else 0o600
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    return tmp.getvalue()


def outputs(payload):
    server = (WIN / "remote.sh").read_bytes()
    if b"\r" in server or not server.startswith(b"#!/"):
        raise ValueError("remote.sh 需要 LF 换行、UTF-8 且无 BOM")
    digest = hashlib.sha256(payload).hexdigest()
    script = (WIN / "start.in").read_text(encoding="utf-8")
    for key, value in (
        ("PAYLOAD_HASH", digest),
        ("RUNNER_HASH", hashlib.sha256(server).hexdigest()),
    ):
        if script.count(key) != 1:
            raise ValueError(key)
        script = script.replace(key, value)
    return {
        WIN / "payload.tar.gz": payload,
        WIN / "payload.sha256": (digest + "  payload.tar.gz\n").encode("ascii"),
        WIN / "Start-5090.cmd": script.replace("\n", "\r\n").encode("utf-8"),
    }


def export():
    dest = HERE / "dist"
    dest.mkdir(exist_ok=True)
    shared = [HERE / "protocol.md", SRC / "CNVSRC-LICENSE.txt", WIN / "payload.tar.gz"]
    targets = {
        "Mochi-5090-Windows": [
            WIN / n for n in ("Start-5090.cmd", "说明.txt", "remote.sh")
        ],
        "Mochi-5090-Mac": [
            MAC / "README.md",
            MAC / "train-on-5090.command",
            WIN / "payload.sha256",
        ],
    }
    for stem, files in targets.items():
        path = dest / (stem + ".zip")
        with ZipFile(path, "w", compression=ZIP_STORED) as bundle:
            for f in shared + files:
                if f.is_symlink():
                    raise ValueError(f)
                bundle.write(f, stem + "/" + f.name)
        with ZipFile(path) as bundle:
            if bundle.testzip() is not None:
                raise ValueError(path)
        print(path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument(
        "--check", action="store_true", help="检查现有包是否与源码一致，不写入"
    )
    modes.add_argument(
        "--export", action="store_true", help="同时在 dist 下生成两个可单独使用的 ZIP"
    )
    args = cli.parse_args()
    if args.check:
        blob = (WIN / "payload.tar.gz").read_bytes()
        # Compare contents instead of compressed bytes. zlib versions need not match.
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
            expected = dict(entries())
            if sorted(archive.getnames()) != sorted(expected):
                raise ValueError("训练包文件清单不匹配，请用 bundle.py 重建")
            for item in archive:
                if (
                    not item.isfile()
                    or archive.extractfile(item).read() != expected[item.name]
                ):
                    raise ValueError(f"{item.name} 与训练包不一致，请用 bundle.py 重建")
        for p, data in outputs(blob).items():
            actual = p.read_bytes()
            if p.suffix == ".sha256":
                actual = actual.replace(b"\r\n", b"\n")
            if actual != data:
                raise ValueError(f"{p.name} 校验未通过")
        print("OK: 130 clips, current training sources, payload and launcher hashes")
        return
    for p, data in outputs(build()).items():
        temp = p.with_name(p.name + ".tmp")
        temp.write_bytes(data)
        temp.replace(p)
        print(p)
    if args.export:
        export()


if __name__ == "__main__":
    main()
