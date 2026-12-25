"""Schema and rejection tests use synthetic metadata and temporary moving patterns only."""

import csv
import importlib.util
import sys
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import prepare_beyond as prep
import score_commands as commands


def artificial_rows():
    words = prep.lexicon()
    for person in range(1, 11):
        pid = f"P{person:02d}"
        lang = "ZH" if person <= 5 else "EN"
        for s in range(1, 13):
            session = f"S{s:02d}"
            task = "emotion" if s <= 9 else "command"
            i = 0
            for j, mode in prep.MODE.items():
                for (task_name, letter), text in words.items():
                    if task_name != task:
                        continue
                    i += 1
                    yield {
                        "tag": f"{pid}-{session}-u{i:02d}",
                        "pid": pid,
                        "lang": lang,
                        "session": session,
                        "set": str(i),
                        "task": task,
                        "code": f"1{j}{letter}",
                        "phonation": mode,
                        "text": text if lang == "ZH" else "Test English fixture",
                    }


class Labels(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.labels = self.path / "mock.csv"
        self.silent = next(r for r in artificial_rows() if r["phonation"] == "Silent")

    def write_rows(self, rows):
        with self.labels.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(self.silent))
            w.writeheader()
            w.writerows(rows)

    def test_tag_counts(self):
        self.write_rows(artificial_rows())
        rows, c = prep.select(self.labels)
        self.assertEqual(len(rows), 375)
        self.assertEqual(c["english_skipped"], 1125)
        self.assertEqual(c["Normal_skipped"], 375)
        self.assertEqual(c["Whispered_skipped"], 375)
        self.assertEqual(c["unique_texts"], 15)
        self.assertEqual(
            Counter(x["task"] for x in rows), {"emotion": 225, "command": 150}
        )
        self.assertEqual(
            Counter(x["part"] for x in rows), {"train": 225, "valid": 75, "test": 75}
        )
        self.assertTrue(
            all(x["lang"] == "ZH" and x["phonation"] == "Silent" for x in rows)
        )

    def test_joint(self):
        self.write_rows(artificial_rows())
        rows, c = prep.select(self.labels, "joint")
        self.assertEqual(
            Counter(x["part"] for x in rows), {"train": 135, "valid": 15, "test": 15}
        )
        self.assertEqual(c["joint_holdout_skipped"], 210)
        for field in ["pid", "text"]:
            parts = [{r[field] for r in rows if r["part"] == p} for p in prep.GROUPS]
            self.assertEqual(sum(map(len, parts)), len(set.union(*parts)))

    def test_fail_closed(self):
        for patch in [
            {"tag": "../sample"},
            {"lang": "EN"},
            {"text": "好的"},
            {"code": "121"},
            {"phonation": "Whispered"},
            {"set": "17"},
            {"task": "command"},
            {"pid": "P06"},
            {"session": "S33"},
        ]:
            with self.subTest(patch=patch):
                self.write_rows([{**self.silent, **patch}])
                with self.assertRaises(ValueError):
                    prep.select(self.labels)
        self.write_rows([self.silent] * 2)
        with self.assertRaises(ValueError):
            prep.select(self.labels)
        self.write_rows([next(artificial_rows())])
        with self.assertRaises(ValueError):
            prep.select(self.labels)

    def test_alias_and_missing_files(self):
        self.write_rows([dict(self.silent, phonation="Silent Speech", code="131.0")])
        rows, c = prep.select(self.labels)
        self.assertEqual(c["train"], 1)
        with self.assertRaises(ValueError):
            prep.export(rows, c, "speaker", self.path, self.path / "out")
        self.assertFalse((self.path / "out").exists())

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires OpenCV")
    def test_temp_patterns(self):
        import shutil

        import cv2
        import numpy as np

        other = dict(
            self.silent, pid="P04", tag=self.silent["tag"].replace("P01", "P04")
        )
        self.write_rows([self.silent, other])
        rows, c = prep.select(self.labels)

        def create(idx, step):
            path = self.path / (rows[idx]["tag"] + ".mp4")
            writer = cv2.VideoWriter(
                str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25, (96, 96), isColor=False
            )
            try:
                self.assertTrue(writer.isOpened())
                for i in range(25):
                    frame = np.zeros((96, 96), dtype=np.uint8)
                    frame[15:28, step * i : step * i + 5] = 230
                    writer.write(frame)
            finally:
                writer.release()
            return path

        bad = create(0, 0)
        with self.assertRaises(ValueError):
            prep.inspect_crop(bad)
        p = create(0, 1)
        p2 = self.path / (rows[1]["tag"] + ".mp4")
        shutil.copyfile(p, p2)
        with self.assertRaises(ValueError):
            prep.export(rows, c, "speaker", self.path, self.path / "out")
        create(1, 2)
        out = self.path / "out"
        prep.export(rows, c, "speaker", self.path, out)
        for name in ["train", "valid"]:
            with (out / (name + ".csv")).open(encoding="utf-8-sig") as f:
                row = next(csv.DictReader(f))
                self.assertEqual(row["frames"], "25")
                self.assertTrue((out / row["video"]).is_file())
                self.assertEqual(row["text"], self.silent["text"])
        self.assertFalse((out / "test.csv").exists())
        with self.assertRaises(ValueError):
            prep.export(rows, c, "speaker", self.path, out)


class Commands(unittest.TestCase):
    def test_protocol(self):
        plan = commands.load("practice.json")
        order = commands.load("order.json")
        phrases = set((ROOT / "phrases.txt").read_text(encoding="utf-8").splitlines())
        neg = commands.load("negatives.json")
        self.assertEqual(len(phrases), 16)
        self.assertEqual(len(neg), 8)
        self.assertTrue(set(neg.values()) <= phrases)
        self.assertFalse(set(neg) & phrases)
        self.assertEqual(len({t for items in plan.values() for t in items}), 48)
        self.assertEqual(len(order), 48)
        for p in plan:
            self.assertEqual([r["text"] for r in order if r["part"] == p], plan[p])
        self.assertTrue((set(neg) | phrases) <= set(plan["test"]))
        self.assertEqual(len(set(plan["test"]) - set(neg) - phrases), 4)
        silent = lambda _: {"state": "unknown", "text": "", "candidates": []}
        summary = commands.score([(None, ref) for ref in plan["test"]], silent)
        for k, n in [("command", 16), ("negated", 8), ("other", 4)]:
            self.assertEqual(summary[k]["unknown"], n)
            self.assertEqual(summary[k]["candidate"], 0)

    def test_false_positive_and_ambiguity(self):
        def decoder(dummy):
            return {
                "state": dummy,
                "text": "继续" if dummy == "candidate" else "",
                "candidates": ["继续"] if dummy != "unknown" else [],
            }

        d = commands.score(
            [
                ("candidate", "继续"),
                ("candidate", "不要继续"),
                ("ambiguous", "先别跑测试"),
                ("candidate", "先别跑测试"),
                ("unknown", "能把字体调大一点吗"),
            ],
            decoder,
        )
        self.assertEqual(d["command"]["correct"], 1)
        self.assertEqual(d["negated"]["false_candidate"], 2)
        self.assertEqual(d["negated"]["opposite_candidate"], 1)
        self.assertEqual(d["negated"]["ambiguous"], 1)
        self.assertEqual(d["other"]["unknown"], 1)


if __name__ == "__main__":
    unittest.main()
