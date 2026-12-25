import unittest

import torch
from mochi.phrase import Match, PhraseBank, forced_cost


class Fake:
    tokens = ("", "□", "你", "我", "他", "好", "测", "试", "是", "世", "")

    @property
    def lookup(self):
        return {ch: i for i, ch in enumerate(self.tokens) if ch}

    def labels(self, text):
        return [self.lookup.get(ch, 1) for ch in text]


class TestPhrase(unittest.TestCase):
    def test_repeat(self):
        logp = torch.tensor([[0.05, 0.05, 0.9], [0.92, 0.03, 0.05], [0.02, 0.03, 0.95]]).log()
        costs = forced_cost(logp, [[2, 2], [1, 1], [2, 2, 2]])
        self.assertAlmostEqual(
            torch.exp(torch.tensor(-costs[0])).item(), 0.9 * 0.92 * 0.95, places=6
        )
        self.assertLess(costs[0], costs[1])
        self.assertEqual(costs[2], float("inf"))

    def test_no_forced_prediction(self):
        model = Fake()
        p = PhraseBank(model, ["你好", "我好", "测试"])
        logits = torch.full((6, len(model.tokens)), -12.0)
        logits[:, 0] = 15.0
        ranked = p.rank(logits)
        self.assertEqual(p.decide(ranked), ("unknown", []))

    def test_tone_and_missing_spellings(self):
        p = PhraseBank(Fake(), ["试", "是", "世"])
        logits = torch.full((4, len(Fake.tokens)), -15.0)
        logits[0, 0] = logits[1, 7] = logits[2:, 0] = 20.0
        result = p.rank(logits)
        self.assertEqual(p.decide(result)[0], "ambiguous")
        self.assertEqual({s.text for s in p.decide(result)[1]}, {"试", "是", "世"})

    def test_bad_text(self):
        with self.assertRaises(ValueError):
            PhraseBank(Fake(), [""])
        with self.assertRaises(ValueError):
            PhraseBank(Fake(), ["试123"])

    def test_quality_gate(self):
        self.assertEqual(PhraseBank.decide([]), ("unknown", []))
        self.assertEqual(PhraseBank.decide([Match("好", 5, 5, ("hao",))])[0], "unknown")
        p = PhraseBank(Fake(), ["你好", "测试", "你好"])
        self.assertEqual(len(p.bank), 2)
        logits = torch.full((6, len(Fake.tokens)), -10.0)
        logits[0, 0] = logits[1, 2] = logits[2, 0] = logits[3, 5] = logits[4:, 0] = 10.0
        rank = p.rank(logits)
        self.assertEqual(rank[0].text, "你好")
        self.assertEqual(p.decide(rank)[0], "candidate")
