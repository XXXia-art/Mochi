"""Personal calibration with a disjoint validation set and a no-regression gate."""

import hashlib
import os
import tempfile
from pathlib import Path

import torch

from .adapt import fit
from .phrase import han
from .recognize import difference


def check_examples(train, valid):
    if not train or not valid:
        raise ValueError("请分别提供学习样本和验证样本")
    if {t for _, t in train} & {t for _, t in valid}:
        raise ValueError("学习和验证不能包含相同原句")

    def feature_key(x):
        return hashlib.sha256(x.detach().float().cpu().numpy().tobytes()).digest()

    if {feature_key(x) for x, _ in train} & {feature_key(x) for x, _ in valid}:
        raise ValueError("学习和验证不能重复使用同一段视频")


@torch.inference_mode()
def direct_errors(net, examples, op=None):
    mistakes = total = exact = 0
    for h, ref in examples:
        encoded = op(h) if op is not None else h
        ids = net.greedy(net.ctc(encoded))
        text = net.text(ids)
        err, _ = difference(ref, text)
        mistakes += err
        total += len(ref)
        exact += int(err == 0)
    return {
        "errors": mistakes,
        "characters": total,
        "cer": round(mistakes / max(total, 1), 5),
        "exact": exact,
        "clips": len(examples),
    }


def calibrate(net, train, valid, out, epochs=5, lr=0.0015, progress=None):
    check_examples(train, valid)
    base = direct_errors(net, valid)
    out = Path(out)
    log = {"base": base, "epochs": [], "best": base, "chosen": 0, "saved": False}
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmpdir:
        tmp = Path(tmpdir) / "adapter.pt"

        def assess(k, layer, train_loss):
            score = direct_errors(net, valid, layer)
            score["epoch"] = k
            log["epochs"].append(score)
            if progress is not None:
                progress(score)
            if score["errors"] < log["best"]["errors"]:
                log["chosen"] = k
                log["best"] = score
                layer.save(tmp)

        fit(net, train, epochs=epochs, batch=min(6, len(train)), lr=lr, callback=assess)
        if log["chosen"]:
            os.replace(tmp, out)
            log["saved"] = True
    return log


def validated_text(raw):
    import re

    text = han(raw)
    if not text or re.search("[a-zA-Z0-9]", raw):
        raise ValueError("请用汉字填写实际默念的原句，数字也请写成汉字")
    return text
