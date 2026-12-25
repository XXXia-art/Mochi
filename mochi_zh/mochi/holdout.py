"""One-way, in-memory scoring for previously unseen dictation clips."""

import hashlib

import torch

from .recognize import difference, transcribe


def fingerprint(x):
    arr = x.detach().float().cpu().contiguous().numpy()
    return hashlib.sha256(arr.tobytes()).digest()


class Holdout:
    """Each reference is received *after* visual decoding. No examples train the reader."""

    def __init__(self):
        self.keyset = set()
        self.used = set()
        self.total = 0
        self.support = {"output": 0, "kept": 0, "correct": 0}
        self.errors = {
            k: 0 for k in ("base_direct", "current_direct", "base_final", "current_final")
        }
        self.exact = {k: 0 for k in self.errors}

    def report(self):
        return {
            "clips": len(self.used),
            "characters": self.total,
            "errors": self.errors.copy(),
            "exact": self.exact.copy(),
            "support": self.support.copy(),
            "cer": {k: v / max(1, self.total) for k, v in self.errors.items()},
        }

    @torch.inference_mode()
    def add(self, reader, hidden, ref, predictions, beam, other):
        if not ref:
            raise ValueError("请填写实际默念的原文")
        if "direct" not in predictions:
            raise ValueError("独立测试只能使用自由听写")
        fkey = fingerprint(hidden)
        if ref in self.used or ref in {t for x, t in other}:
            raise ValueError("测试必须使用没学习、没验证、没测过的新句子")
        if fkey in self.keyset or fkey in {fingerprint(x) for x, t in other}:
            raise ValueError("这段画面已使用过，请录制新视频")
        plain = predictions
        if reader.adapter is not None:
            plain = transcribe(reader.net, hidden[None].to(reader.net.device), beam)
        output = {
            "base_direct": plain["direct"],
            "current_direct": predictions["direct"],
            "base_final": plain["text"],
            "current_final": predictions["text"],
        }
        mask = predictions.get("supported", "")
        flags = difference(predictions["text"], ref)[1]
        self.support["output"] += len(flags)
        self.support["kept"] += sum(c != "□" for c in mask)
        self.support["correct"] += sum(c != "□" and ok for c, ok in zip(mask, flags))
        self.keyset.add(fkey)
        self.used.add(ref)
        self.total += len(ref)
        for key, text in output.items():
            self.errors[key] += difference(text, ref)[0]
            self.exact[key] += int(text == ref)
        return {"original": plain["text"], "current": predictions["text"]}
