"""Frame-only loading; do not request, decode or write audio."""

from pathlib import Path

import cv2
import numpy as np
import torch


def read_crops(path):
    if not Path(path).is_file():
        raise ValueError("请指定本地视频")
    cap = cv2.VideoCapture(str(path))
    out = []
    try:
        if not cap.isOpened():
            raise ValueError("打不开文件")
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not np.isfinite(fps) or not 8 <= fps <= 240:
            raise ValueError("视频帧率无效")
        while True:
            ok, img = cap.read()
            if not ok:
                break
            if len(out) >= round(fps * 30):
                raise ValueError("单次请使用不超过 30 秒的视频")
            h, w = img.shape[:2]
            if h != w or h < 88:
                raise ValueError("需要对齐后的 96×96 唇部方形视频")
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if w not in (88, 96):
                img = cv2.resize(img, (96, 96), interpolation=cv2.INTER_AREA)
            out.append(img)
    finally:
        cap.release()
    return resample(np.asarray(out), fps)


def resample(crops, fps):
    if len(crops) < 4 or not np.isfinite(fps) or not 8 <= fps <= 240 or len(crops) * 25 < fps * 4:
        raise ValueError("视频太短或帧率无效")
    if abs(fps - 25) < 0.01:
        return crops
    count = round(len(crops) * 25 / fps)
    return crops[np.minimum(len(crops) - 1, np.rint(np.arange(count) * fps / 25).astype(int))]


def prepare(crops, device, zoom=1, dx=0, dy=0):
    _n, h, w = crops.shape
    if (h, w) == (88, 88) and zoom == 1 and not (dx or dy):
        a = crops
    elif (h, w) == (96, 96) and zoom == 1 and abs(dx) <= 4 and abs(dy) <= 4:
        a = crops[:, 4 + dy : 92 + dy, 4 + dx : 92 + dx]
    else:
        M = np.float32(
            [
                [zoom, 0, 43.5 - zoom * ((w - 1) * 0.5 + dx)],
                [0, zoom, 43.5 - zoom * ((h - 1) * 0.5 + dy)],
            ]
        )
        a = np.stack(
            [cv2.warpAffine(i, M, (88, 88), borderMode=cv2.BORDER_REPLICATE) for i in crops]
        )
    return (
        torch.from_numpy(np.ascontiguousarray(a)).to(device=device, dtype=torch.float32) / 255.0
        - 0.421
    ) / 0.165
