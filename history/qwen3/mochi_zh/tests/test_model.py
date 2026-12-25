"""Optional integration checks exercise the pinned visual weights without a person's video."""

import os
import unittest
from pathlib import Path

import numpy as np
import torch
from mochi.recognize import Reader
from mochi.resources import check


@unittest.skipUnless(
    os.getenv("MOCHI_TEST_MODELS"), "Set MOCHI_TEST_MODELS to a verified local model folder"
)
class RealModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        folder = Path(os.environ["MOCHI_TEST_MODELS"])
        check(folder)
        cls.reader = Reader(folder)
        cls.net = cls.reader.net
        crops = np.random.default_rng(38).integers(0, 256, (17, 96, 96), dtype=np.uint8)
        cls.h = cls.reader.features(crops)

    @torch.inference_mode()
    def test_pinned_vocabulary_and_features(self):
        self.assertEqual(tuple(self.h.shape), (1, 17, 768))
        logits = self.net.ctc(self.h)
        self.assertTrue(torch.isfinite(logits).all())
        self.assertEqual(tuple(logits.shape), (1, 17, 4470))
        self.assertEqual(self.net.text(self.net.labels("请继续写代码")), "请继续写代码")
        self.assertEqual(self.net.text(self.net.labels("啊龘")), "啊□")

    @torch.inference_mode()
    def test_incremental_attention(self):
        for backwards in (False, True):
            dec = self.net.decoder(self.h, reverse=backwards)
            ids = torch.tensor([[self.net.eos] + self.net.labels("测试一下")])
            full, _ = dec.run(ids)
            outputs = []
            history = None
            for j in range(ids.size(1)):
                step, history = dec.run(ids[:, j : j + 1], history, j)
                outputs.append(step)
            torch.testing.assert_close(full, torch.cat(outputs, dim=1), atol=3e-5, rtol=1e-5)
            target = ids.roll(-1, 1)
            expected = full.gather(-1, target[:, :, None]).sum()
            observed = dec.score([ids[0, 1:].tolist()])[0]
            torch.testing.assert_close(observed, expected)
