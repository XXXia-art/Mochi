import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from mochi.adapt import Residual
from mochi.holdout import Holdout
from mochi.lab import Session
from mochi.personal import calibrate, check_examples, direct_errors, validated_text
from mochi.recognize import Reader, difference
from mochi.resources import ROOT


class Tiny:
    device = torch.device("cpu")
    tokens = ("", "□", "你", "好", "啊", "")
    eos = 5

    def labels(self, text):
        return [self.tokens.index(c) for c in text]

    def ctc(self, h):
        return h[..., :6]

    def greedy(self, y):
        return [i for i in y.argmax(-1).unique_consecutive().tolist() if i not in {0, 5}]

    def text(self, ids):
        return "".join(self.tokens[i] for i in ids)


def feat(token):
    h = torch.zeros((5, 768))
    h[:, 0] = 2
    h[2, token] = 5
    return h


class IndividualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_practice_disjoint(self):
        parts = json.loads((ROOT / "practice.json").read_text(encoding="utf-8"))
        self.assertEqual([len(parts[k]) for k in ("train", "valid", "test")], [12, 4, 10])
        whole = [validated_text(t) for texts in parts.values() for t in texts]
        self.assertEqual(len(set(whole)), len(whole))

    def test_matching_and_repeats(self):
        for a, b, err, same in [
            ("我是我", "我是", 1, [True, True, False]),
            ("你好吗", "你啊吗", 1, [True, False, True]),
            ("明天", "明年冬天", 2, [True, True]),
            ("", "边界", 2, []),
        ]:
            self.assertEqual(difference(a, b), (err, same))
        self.assertEqual(validated_text("请，继续。"), "请继续")
        for s in ("", "好abc", "123", "重试3次"):
            with self.assertRaises(ValueError):
                validated_text(s)

    def test_duplicate_text_and_features(self):
        train = [(feat(2), "你")]
        for valid in ([], [(feat(3), "你")], [(feat(2).clone(), "好")]):
            with self.assertRaises(ValueError):
                check_examples(train, valid)

    def test_train_and_retain_base(self):
        tr, va = [(feat(2), "你")], [(feat(3), "好")]
        m = Tiny()
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "adapter.pt"
            with torch.inference_mode():
                tr = [(tr[0][0].clone(), tr[0][1])]
            r = calibrate(m, tr, va, dest, epochs=2)
            self.assertEqual(len(r["epochs"]), 2)
            self.assertFalse(r["saved"])
            self.assertFalse(dest.exists())
            self.assertEqual(direct_errors(m, va)["errors"], 0)

    def test_keep_earlier_epoch(self):
        def train(m, records, callback, **kw):
            layer = Residual(width=1).eval()
            with torch.no_grad():
                layer.up.bias[3] = 9
                callback(1, layer, 1)
                layer.up.bias[3] = 0
                callback(2, layer, 0)

        with tempfile.TemporaryDirectory() as d, patch("mochi.personal.fit", train):
            path = Path(d) / "best.pt"
            tr = [(feat(2), "你")]
            # Use blank input except for the middle frame. Override a fixed bias to repair it.
            va = [(feat(4), "好")]
            r = calibrate(Tiny(), tr, va, path, epochs=2)
            self.assertTrue(r["saved"])
            self.assertEqual(r["chosen"], 1)
            self.assertEqual(direct_errors(Tiny(), va, Residual.load(path))["errors"], 0)

    def test_unseen_only_and_same_clip(self):
        m = Tiny()
        reader = Reader.__new__(Reader)
        reader.net = m
        reader.adapter = None
        result = {"direct": "你", "text": "你"}
        ex = Holdout()
        with self.assertRaises(ValueError):
            ex.add(reader, feat(2), "你", result, 1, [(feat(2), "好")])
        with self.assertRaises(ValueError):
            ex.add(reader, feat(2), "你", result, 1, [(feat(4), "你")])
        with self.assertRaises(ValueError):
            ex.add(reader, feat(2), "你", {"text": "你"}, 1, [])
        ex.add(reader, feat(2), "你", result, 1, [])
        self.assertEqual(ex.report()["exact"]["base_final"], 1)
        self.assertEqual(ex.report()["cer"]["current_final"], 0)
        with self.assertRaises(ValueError):
            ex.add(reader, feat(4), "你", result, 1, [])
        with self.assertRaises(ValueError):
            ex.add(reader, feat(2), "好", result, 1, [])
        self.assertEqual(ex.report()["characters"], 1)

    def test_lock_after_first_test_and_clear(self):
        reader = Reader.__new__(Reader)
        reader.net = Tiny()
        reader.adapter = None
        lab = Session(reader, 6)
        lab.latest = ("token", feat(2), {"text": "你", "direct": "你"})
        lab.add({"sample": "token", "part": "test", "text": "你好"})
        self.assertEqual(lab.progress()["test"]["cer"]["base_final"], 0.5)
        lab.latest = ("other", feat(3), {})
        with self.assertRaises(ValueError):
            lab.add({"sample": "other", "part": "train", "text": "好"})
        with self.assertRaises(ValueError):
            lab.fit()
        self.assertEqual(lab.reset()["test"]["clips"], 0)
        self.assertIsNone(lab.latest)

    def test_no_calibration_on_closed_phrases(self):
        reader = Reader.__new__(Reader)
        reader.net = Tiny()
        reader.adapter = lambda h: (_ for _ in ()).throw(AssertionError("must not apply"))
        with patch("mochi.recognize.match", return_value={"state": "unknown"}):
            self.assertEqual(reader.recognize(feat(2)[None], bank=object())["state"], "unknown")
