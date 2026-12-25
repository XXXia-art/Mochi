"""A local clip stores RGB pixels, no faces, audio, names or guessed transcripts."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import numpy as np

from assets import use_repo
from timing import FPS, MAX_FRAMES

FORMAT = "mochi-cn23-rgb-1"


def validate(roi):
    if (
        roi.ndim != 4
        or roi.shape[1:] != (96, 96, 3)
        or roi.dtype != np.uint8
        or not 1 <= len(roi) <= MAX_FRAMES
    ):
        raise ValueError("需要 uint8 RGB [T,96,96,3]，1 ≤ T ≤ 749")


def save_clip(out, clip, source):
    validate(clip.roi)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = folder / f"mouth-{uuid.uuid4().hex[:16]}.npz"
    with tempfile.NamedTemporaryFile(
        mode="wb", dir=folder, suffix=".part", delete=False
    ) as f:
        tmp = Path(f.name)
        try:
            np.savez(
                f,
                format=FORMAT,
                roi_rgb=clip.roi,
                fps=FPS,
                start_tick=clip.start,
                stop_tick=clip.end,
                ended_by=clip.reason,
                source=source,
            )
            f.close()
            os.replace(tmp, name)
        finally:
            tmp.unlink(missing_ok=True)
    return name


def load_clip(path):
    # Only open this tool's local archives. Never deserialize Python objects.
    with np.load(path, allow_pickle=False) as f:
        if f["format"].item() != FORMAT or f["fps"].item() != FPS:
            raise ValueError("片段格式或帧率不匹配")
        roi = f["roi_rgb"]
        validate(roi)
        if f["stop_tick"].item() - f["start_tick"].item() != len(roi):
            raise ValueError("时间与帧数不匹配")
        return roi


def model_input(roi):
    """Convert RGB [T,96,96,3] to the official encoder's [1,T,1,88,88]."""
    validate(roi)
    use_repo()
    import torch
    from datamodule.transforms import VideoTransform

    frames = (
        torch.from_numpy(np.ascontiguousarray(roi)).permute(0, 3, 1, 2).contiguous()
    )
    return VideoTransform("test")(frames).unsqueeze(0).contiguous()
