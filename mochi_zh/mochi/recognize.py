"""Chinese dictation and explicit phrase recognition share visual features."""

from pathlib import Path

import torch

from .adapt import Residual
from .network import Network
from .search import search
from .support import supported
from .video import prepare, read_crops


def difference(a, b):
    """Returns whether each character of a is matched by the edit alignment with b."""
    n, m = len(a), len(b)
    costs = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        costs[i][0] = i
    for j in range(m + 1):
        costs[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            costs[i][j] = min(
                costs[i - 1][j] + 1,
                costs[i][j - 1] + 1,
                costs[i - 1][j - 1] + (a[i - 1] != b[j - 1]),
            )
    same = [False] * n
    i, j = n, m
    while i and j:
        if costs[i][j] == costs[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            same[i - 1] = a[i - 1] == b[j - 1]
            i -= 1
            j -= 1
        elif costs[i][j] == costs[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    return costs[n][m], same


def rerank(candidates):
    # Beam construction uses 30% CTC. Revisit the completed sentences with
    # more emphasis on both attention directions, plus a mild insertion cost.
    return sorted(
        candidates, key=lambda p: p.rank(ctc=0.1, reverse=0.25, bonus=-0.5), reverse=True
    )


def transcribe(net, hidden, beam=6):
    logits = net.ctc(hidden)[0]
    greedy = net.text(net.greedy(logits))
    if not greedy and logits.softmax(-1)[:, 0].mean().item() > 0.97:
        return {
            "state": "uncertain",
            "text": "",
            "candidates": [],
            "agreement": "",
            "supported": "",
            "direct": "",
        }
    paths = search(net, hidden, logits, beam=beam)
    ranked = rerank(paths)
    words = [net.text(p.ids) for p in ranked[:3]]
    if not words:
        return {
            "state": "uncertain",
            "text": "",
            "candidates": [],
            "agreement": "",
            "supported": "",
            "direct": greedy,
        }
    text = words[0]
    flags = difference(text, greedy)[1]
    # Consensus only describes agreement between the visual decoders.
    # They share a backbone and may all be wrong.
    agreement = "".join(char if flag else "□" for char, flag in zip(text, flags))
    strong = supported(net, hidden, ranked[0].ids, flags, logits)
    return {
        "state": "review",
        "text": text,
        "candidates": words,
        "agreement": agreement,
        "supported": strong,
        "direct": greedy,
    }


def match(net, hidden, bank):
    logits = net.ctc(hidden)[0]
    rank = bank.rank(logits)
    state, choices = bank.decide(rank)
    return {
        "state": state,
        "text": choices[0].text if state == "candidate" else "",
        "candidates": [c.text for c in choices],
    }


class Reader:
    def __init__(self, models, device="cpu", adapter=None):
        self.folder = Path(models)
        self.net = Network(self.folder, device)
        self.adapter = Residual.load(adapter, device) if adapter else None

    @torch.inference_mode()
    def features(self, crops):
        x = prepare(crops, self.net.device)
        return self.net.encode(x[None])

    @torch.inference_mode()
    def recognize(self, hidden, bank=None, beam=6):
        # The user layer is validated for dictation. The closed-set rejection
        # thresholds were measured on unmodified visual scores only.
        if bank is not None:
            return match(self.net, hidden, bank)
        if self.adapter is not None:
            hidden = self.adapter(hidden)
        return transcribe(self.net, hidden, beam)

    def file(self, path, aligned=False, bank=None, beam=6):
        if aligned:
            crops = read_crops(path)
            info = {}
        else:
            from .face import Tracker

            with Tracker(self.folder) as tracker:
                crops, info = tracker.video(path)
        result = self.recognize(self.features(crops), bank, beam)
        return dict(frames=len(crops), **info, **result)
