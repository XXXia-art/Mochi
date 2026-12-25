"""Fetch CC BY 4.0 normal-speech test clips, without persisting any audio.

Source: Zhou, Jian (Anhui University), An Audio-Visual Whisper Database in
Chinese. https://doi.org/10.5281/zenodo.17424107
License: https://creativecommons.org/licenses/by/4.0/
Changes: subset normal/ only, video stream copied unchanged, discard all others.
Requirements: Python 3.10+, requests, ffmpeg and ffprobe. No corpus files bundled.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import struct
import subprocess
import sys
import threading
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
API = "https://zenodo.org/api/records/17424107"
SPEAKERS = ("Fdx", "Fhy", "Flrm", "Fpxj", "Fwml", "Mccy", "Mdyf", "Mlt", "Mpc", "Mwq")
MIN_INTERVAL = 1.15
lock = threading.Lock()
last = 0.0


def get(url, start=None, stop=None, total=None):
    """Bounded byte ranges only for archives. Check Content-Range before reading."""
    global last
    headers = {"Accept-Encoding": "identity"}
    if start is not None:
        if not 0 <= start < stop <= total or stop - start > 32 * 1024**2:
            raise ValueError("Invalid byte range")
        headers["Range"] = f"bytes={start}-{stop - 1}"
    for attempt in range(4):
        with lock:
            delay = last + MIN_INTERVAL - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            last = time.monotonic()
        try:
            with requests.get(url, headers=headers, stream=True, timeout=(20, 90)) as r:
                if r.status_code == 429:
                    with lock:
                        last = max(
                            last,
                            time.monotonic() + int(r.headers.get("Retry-After") or 60),
                        )
                r.raise_for_status()
                if start is not None:
                    actual = r.headers.get("Content-Range")
                    if (
                        r.status_code != 206
                        or actual != f"bytes {start}-{stop - 1}/{total}"
                    ):
                        raise ValueError(f"Range not honored: {r.status_code} {actual}")
                data = r.content
                if start is not None and len(data) != stop - start:
                    raise OSError("Short response")
                return data
        except (requests.RequestException, OSError) as e:
            if attempt == 3:
                raise
            print("RETRY", url, attempt + 1, e, flush=True)
            time.sleep(3 * (2**attempt))


class DirectoryOnly(io.BytesIO):
    """Supply an in-memory ZIP directory while preserving original offsets."""

    def __init__(self, data, base):
        super().__init__(data)
        self.base = base

    def seek(self, pos, whence=0):
        if whence == 0:
            pos -= self.base
        return super().seek(pos, whence) + self.base

    def tell(self):
        return super().tell() + self.base


def directory(url, size):
    tail = get(url, size - 512, size, size)
    end = tail.rfind(b"PK\x05\x06")
    if end < 0:
        raise ValueError("ZIP footer not found")
    start = struct.unpack_from("<I", tail, end + 16)[0]
    zip64 = tail.rfind(b"PK\x06\x06", 0, end)
    if zip64 >= 0:
        start = struct.unpack_from("<Q", tail, zip64 + 48)[0]
    data = get(url, start, size, size)
    with zipfile.ZipFile(DirectoryOnly(data, start)) as z:
        selected = {}
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            m = re.search(r"(?:^|/)normal/(\d+)/\1\.avi$", name, re.IGNORECASE)
            if not m:
                continue
            num = int(m.group(1))
            if num in selected:
                raise ValueError("Ambiguous source number")
            selected[num] = {
                "name": name,
                "start": info.header_offset,
                "length": info.compress_size,
                "size": info.file_size,
                "crc": info.CRC,
            }
        if not selected:
            raise ValueError(
                f"No normal/ recordings in {url}: {[i for i in z.namelist() if i.lower().endswith('.avi')][:2]}"
            )
    return selected


def entry(url, size, item):
    a = item["start"]
    b = get(url, a, min(size, a + item["length"] + 512), size)
    h = struct.unpack_from("<4s5H3I2H", b)
    if h[0] != b"PK\x03\x04" or h[2] & 1 or h[3] not in (0, 8):
        raise ValueError("Unsupported ZIP member")
    if b[30 : 30 + h[-2]].replace(b"\\", b"/") != item["name"].encode("ascii"):
        raise ValueError("Unexpected ZIP member name")
    pos = 30 + sum(h[-2:])
    if pos > 512 or item["size"] > 64 * 1024**2:
        raise ValueError("Unexpected ZIP member size")
    raw = b[pos : pos + item["length"]]
    if h[3] == 8:
        d = zlib.decompressobj(-15)
        raw = d.decompress(raw, item["size"] + 1)
        if not d.eof:
            raise ValueError("Incomplete DEFLATE stream")
    if len(raw) != item["size"] or zlib.crc32(raw) != item["crc"]:
        raise ValueError("Bad ZIP length or CRC")
    return raw


def probe(path):
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration",
            "-of",
            "json",
            str(path),
        ]
    )
    info = json.loads(out)["streams"]
    if (
        len(info) != 1
        or info[0]["codec_type"] != "video"
        or int(info[0]["nb_frames"]) < 1
    ):
        raise ValueError(f"Unexpected streams: {info}")
    return info[0]


def video_only(path, raw):
    tmp = path.with_suffix(".part.avi")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-i",
                "pipe:0",
                "-map",
                "0:v:0",
                "-map_metadata",
                "-1",
                "-c:v",
                "copy",
                "-an",
                "-sn",
                "-dn",
                str(tmp),
            ],
            input=raw,
            check=True,
        )
        info = probe(tmp)
        tmp.replace(path)
        return info
    finally:
        tmp.unlink(missing_ok=True)


def plan():
    ids = random.Random(202505).sample(range(104, 204), 60)
    return [(s, n) for i, s in enumerate(SPEAKERS) for n in ids[i * 6 : (i + 1) * 6]]


def save(rows, path):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "speaker", "number", "video"])
        for sp, n in rows:
            writer.writerow([f"{sp}_{n}", sp, n, f"inputs/{sp}_{n}.avi"])
    tmp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=HERE)
    ap.add_argument("--workers", type=int, choices=[1, 2, 3, 4], default=3)
    ap.add_argument(
        "--debug",
        action="store_true",
        help="Also fetch Mlt_104 outside the test manifest",
    )
    args = ap.parse_args()
    out = args.root
    (out / "inputs").mkdir(parents=True, exist_ok=True)
    cache = out / ".zip_index"
    cache.mkdir(exist_ok=True)
    record = json.loads(get(API))
    if record["metadata"]["license"]["id"] != "cc-by-4.0":
        raise ValueError("Check license")
    files = {f["key"][:-4]: f for f in record["files"] if f["key"].endswith(".zip")}
    if tuple(sorted(files)) != SPEAKERS:
        raise ValueError("Archive list changed")
    jobs = plan()
    save(jobs, out / "plan.csv")

    def worker(sp):
        rec = files[sp]
        size = rec["size"]
        url = API + "/files/" + rec["key"] + "/content"
        path = cache / (sp + "-" + rec["checksum"].split(":")[-1] + ".json")
        wanted = [n for s, n in jobs if s == sp]
        if args.debug and sp == "Mlt":
            wanted.append(104)
        selected = None
        for n in wanted:
            dest = out / "inputs" / f"{sp}_{n}.avi"
            if dest.exists():
                probe(dest)
                yield n
                continue
            if selected is None:
                if path.exists():
                    selected = {
                        int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()
                    }
                else:
                    print("INDEX", sp, flush=True)
                    selected = directory(url, size)
                    path.write_text(json.dumps(selected, sort_keys=True))
                    print("INDEXED", sp, len(selected), flush=True)
            item = selected[n]
            if (
                not item["name"].lower().endswith(f"/normal/{n}/{n}.avi")
                and item["name"].lower() != f"normal/{n}/{n}.avi"
            ):
                raise ValueError(f"Wrong speech mode or phrase number for {dest.name}")
            raw = entry(url, size, item)
            info = video_only(dest, raw)
            print(
                "OK",
                dest.name,
                info["width"],
                info["height"],
                info["r_frame_rate"],
                info["nb_frames"],
                flush=True,
            )
            yield n

    good = set()
    ms_lock = threading.Lock()

    def fetch(sp):
        for n in worker(sp):
            with ms_lock:
                good.add((sp, n))
                save([x for x in jobs if x in good], out / "manifest.csv")

    with ThreadPoolExecutor(args.workers) as pool:
        tasks = {pool.submit(fetch, s): s for s in SPEAKERS}
        for future in as_completed(tasks):
            try:
                future.result()
            except (
                OSError,
                ValueError,
                KeyError,
                zipfile.BadZipFile,
                struct.error,
                zlib.error,
                subprocess.CalledProcessError,
            ) as e:
                print("FAILED", tasks[future], repr(e), file=sys.stderr, flush=True)
    missing = [x for x in jobs if x not in good]
    if missing:
        raise SystemExit(f"Missing {len(missing)} clips. Rerun to resume: {missing}")
    print("DONE", len(jobs))


if __name__ == "__main__":
    main()
