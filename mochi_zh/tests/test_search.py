import itertools
import unittest

import torch
from mochi.search import PrefixCTC


class CTCChecks(unittest.TestCase):
    def test_prefix_exact_with_repeats(self):
        torch.manual_seed(314)
        x = torch.randn(5, 4, dtype=torch.double).softmax(-1)
        paths = {}
        for ids in itertools.product(range(4), repeat=len(x)):
            p = float(x[torch.arange(len(x)), list(ids)].prod())
            seq = tuple(c for c, _ in itertools.groupby(ids) if c != 0)
            paths[seq] = paths.get(seq, 0.0) + p
        for lab in [(1,), (2, 1), (1, 1), (1, 1, 2), (1, 2, 2), (1, 1, 1), (2, 2, 2, 2)]:
            prefix = PrefixCTC(x.log())
            prev = 3
            for c in lab:
                scores, first = prefix.extensions(torch.tensor([prev]), torch.tensor([[1, 2, 3]]))
                prefix.advance(torch.tensor([c]), first[:, c - 1])
                prev = c
            self.assertAlmostEqual(
                scores[0, c - 1].exp().item(),
                sum(p for seq, p in paths.items() if seq[: len(lab)] == lab),
                places=6,
            )
            self.assertAlmostEqual(prefix.complete().exp().item(), paths.get(lab, 0.0), places=6)


if __name__ == "__main__":
    unittest.main()
