import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from benchmark import bootstrap, protocol, verify
from mochi.resources import check, setup
from mochi.samples import read_set


def write_demo(path, change=None, static=False):
    data = [("train", "开始"), ("valid", "保存"), ("test", "测试")]
    items = [
        {"part": k, "text": text, "file": f"{i:03d}.gray", "frames": 10}
        for i, (k, text) in enumerate(data, 1)
    ]
    if change:
        change(items)
    meta = {"format": "mochi-gray-1", "width": 96, "height": 96, "fps": 25, "records": items}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(meta))
        for i in range(1, 4):
            pixels = np.zeros((10, 96, 96), np.uint8)
            if not static:
                pixels[2, 0, 0] = i
            z.writestr(f"{i:03d}.gray", pixels.tobytes())


class ZipTests(unittest.TestCase):
    def test_accept_offline_frames(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clips.zip"
            write_demo(p)
            group = read_set(p)
        self.assertEqual(group["valid"][0][0].shape, (10, 96, 96))
        self.assertEqual(group["train"][0][1], "开始")

    def test_reject_unsafe_or_invalid_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clips.zip"
            for change in (
                {"frames": 99},
                {"frames": 999999999},
                {"file": "../001.gray"},
                {"part": "invalid"},
                {"text": "测试"},
                {"text": "one"},
            ):
                write_demo(p, lambda items, change=change: items[0].update(change))
                with self.assertRaises(ValueError):
                    read_set(p)
            write_demo(p, static=True)
            with self.assertRaisesRegex(ValueError, "静止"):
                read_set(p)
            p.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                read_set(p)


class ModelChecks(unittest.TestCase):
    def test_verify_before_replacing_files(self):
        good = b"test-weights"
        files = {
            "a.pth": (
                "https://invalid.example/model",
                hashlib.sha256(good).hexdigest(),
                len(good),
            )
        }
        with patch("mochi.resources.FILES", files), tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.pth"
            p.write_bytes(b"previous")
            with (
                patch(
                    "mochi.resources.urllib.request.urlopen",
                    return_value=io.BytesIO(b"x" * len(good)),
                ),
                self.assertRaises(ValueError),
            ):
                setup(d, lambda _: None)
            self.assertEqual(p.read_bytes(), b"previous")
            self.assertEqual(len(list(Path(d).iterdir())), 1)
            with patch("mochi.resources.urllib.request.urlopen", return_value=io.BytesIO(good)):
                setup(d, lambda _: None)
            check(d)
            with patch(
                "mochi.resources.urllib.request.urlopen", side_effect=AssertionError("network")
            ):
                setup(d, lambda _: None)
            p.write_bytes(b"y" * len(good))
            with self.assertRaises(ValueError):
                check(d)


class ProtocolChecks(unittest.TestCase):
    def test_no_cross_part_overlap(self):
        with self.assertRaises(ValueError):
            verify([("a", "s", "甲")], [], [("a", "s", "乙")])
        with self.assertRaises(ValueError):
            verify([], [("a", "s", "甲")], [("b", "s", "甲")])
        verify([("a", "s", "甲")], [("b", "s", "乙")], [("c", "s", "丙")])

    def test_replication_dedup(self):
        rows = []
        for speaker in ("a", "b"):
            for i in range(25):
                text = chr(0x4E00 + i) * (14 if i < 8 else 21)
                rows.append((f"{speaker}_{i}", speaker, text))
            if speaker == "b":
                rows.append(("b_26", speaker, "短句"))
        with patch("benchmark.metadata", return_value=rows):
            jobs = protocol(Path("."), "replication")
        self.assertEqual(len(jobs), 1)
        self.assertEqual([len(x) for x in jobs[0]], [12, 4, 5])
        verify(*jobs[0])

    def test_bootstrap_clusters(self):
        counts = {c: {"after": 2, "before": 3, "total": 5} for c in "abc"}
        r = bootstrap(counts, "after", "before", "total")
        self.assertEqual(r["speakers"], 3)
        self.assertEqual(r["lower"], 3)
        self.assertAlmostEqual(r["delta_pp"], -20)
        self.assertEqual(r["ci95_pp"], [-20.0, -20.0])
