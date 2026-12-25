"""Download only the pinned GGUF and verify SHA-256. No media uploads."""

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time

NAME = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
SHA256 = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
URL = (
    "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/"
    + NAME
)
SIZE = 2497281120
CHUNK = 24 * 1024 * 1024


def sha256(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / NAME
    if target.exists():
        if sha256(target) != SHA256:
            raise ValueError("Existing file failed verification. Move it aside.")
        return target
    partial = folder / (NAME + ".parts")
    partial.mkdir(exist_ok=True)

    def one(a):
        b = min(SIZE, a + CHUNK)
        part = partial / str(a)
        if part.exists() and part.stat().st_size == b - a:
            return part
        for attempt in range(4):
            tmp = part.with_suffix(".tmp")
            proc = subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--max-filesize",
                    str(b - a),
                    "--max-time",
                    "180",
                    "-r",
                    f"{a}-{b - 1}",
                    URL,
                    "-o",
                    str(tmp),
                ]
            )
            if proc.returncode == 0 and tmp.stat().st_size == b - a:
                tmp.replace(part)
                return part
            time.sleep(2**attempt)
        raise RuntimeError(f"Cannot fetch range starting at {a}")

    tmp = folder / (NAME + ".partial")
    with ThreadPoolExecutor(4) as pool, tmp.open("wb") as out:
        for i, p in enumerate(pool.map(one, range(0, SIZE, CHUNK))):
            out.write(p.read_bytes())
            if i % 5 == 0:
                print(out.tell(), SIZE, flush=True)
    if tmp.stat().st_size != SIZE or sha256(tmp) != SHA256:
        raise ValueError("GGUF checksum failed")
    tmp.replace(target)
    for a in range(0, SIZE, CHUNK):
        (partial / str(a)).unlink()
    partial.rmdir()
    return target


if __name__ == "__main__":
    print("Verified", fetch(Path(__file__).resolve().parents[1] / "models"))
