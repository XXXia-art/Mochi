"""Offline compatibility check. No language decoding, audio or training."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
import yaml

from assets import BASE, CHECKPOINT, check, use_repo
from clips import load_clip, model_input
from mouth import Tracker


def load_model(device):
    check(CHECKPOINT)
    use_repo()
    from datamodule.transforms import TextTransform
    from espnet.nets.pytorch_backend.e2e_asr_transformer import E2E

    cfg = yaml.safe_load(
        (BASE / "conf" / "train_cncvs_4s_30s.yaml").read_text(encoding="utf-8")
    )
    tokens = TextTransform().token_list
    model = E2E(len(tokens), argparse.Namespace(**cfg["model"]["visual_backbone"]))
    state = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    model.load_state_dict(state, strict=True)
    del state
    return model.to(device).eval(), len(tokens)


def main():
    p = argparse.ArgumentParser(
        description="离线检查定位器、指定权重、官方视觉输入和 CTC 维度"
    )
    p.add_argument("--clip", type=Path, help="用采集器保存的本地 .npz 替代测试图案")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    a = p.parse_args()
    if a.device == "cuda" and not torch.cuda.is_available():
        p.error("当前环境无法使用 CUDA，请检查驱动和 PyTorch 构建")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    # This verifies the native landmark library, without opening a camera.
    with Tracker():
        pass
    raw = (
        load_clip(a.clip)
        if a.clip
        else np.random.default_rng(23).integers(0, 256, (12, 96, 96, 3), dtype=np.uint8)
    )
    x = model_input(raw)
    model, vocab = load_model(a.device)
    if (
        x.shape != (1, len(raw), 1, 88, 88)
        or x.dtype != torch.float32
        or not torch.isfinite(x).all()
    ):
        raise ValueError("输入规格错误")
    with torch.inference_mode():
        encoded, _ = model.encoder(x.to(a.device), None)
        logits = model.ctc.log_softmax(encoded)
        if logits.shape != (1, len(raw), vocab) or not torch.isfinite(logits).all():
            raise ValueError("CTC 维度异常或出现非有限数")
    print(
        json.dumps(
            {
                "checkpoint": CHECKPOINT.name,
                "strict": True,
                "device": a.device,
                "parameters": sum(p.numel() for p in model.parameters()),
                "test": "local_clip" if a.clip else "synthetic",
                "rgb": list(raw.shape),
                "model_input": list(x.shape),
                "encoder": list(encoded.shape),
                "ctc": list(logits.shape),
                "finite": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        raise SystemExit(f"校验未完成，{exc}") from exc
