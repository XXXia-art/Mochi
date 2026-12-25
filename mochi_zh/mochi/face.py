"""Stable mouth crops from a single consenting speaker. Pixel data stays local."""

from pathlib import Path

import cv2
import numpy as np

from .video import resample

# Approximate camera-space reference at the scale of a 96 px speech crop.
# Use the nose, eye corners and lip corners for rotation and scale, then
# center on a low-pass estimate of the mouth relative to the head.
ANCHORS = np.float32(
    [[0, -51], [0, -21], [-37, -63], [-16.5, -63], [16.5, -63], [37, -63], [-22.5, 0], [22.5, 0]]
)
INDICES = (6, 2, 33, 133, 362, 263, 61, 291, 0, 17, 13, 14, 78, 308)


def transform(points, index):
    raw = points[index]
    local = points[max(0, index - 6) : index + 7]
    center = local[:, :6].mean(axis=1, keepdims=True)
    smoothed = (local - center).mean(0) + raw[:6].mean(0)
    a = smoothed[:8] - smoothed[:8].mean(0)
    b = ANCHORS - ANCHORS.mean(0)
    den = float((a * a).sum())
    if den < 1:
        raise ValueError("面部定位无效")
    cos = float((a * b).sum()) / den
    sin = float((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()) / den
    rot = np.float32([[cos, -sin], [sin, cos]])
    lip_center = smoothed[[6, 7, 8, 9, 10, 11]].mean(0)
    offset = 47.5 - rot @ lip_center
    return np.column_stack((rot, offset))


def interpolate(points):
    valid = [i for i, p in enumerate(points) if p is not None]
    if len(valid) < len(points) * 0.78 or len(valid) < 5:
        raise ValueError("嘴唇跟踪不足，请正对镜头，保持面部清晰")
    if max(np.diff([-1] + valid + [len(points)])) > 7:
        raise ValueError("跟踪中断时间过长，请重新采集")
    arr = np.asarray([points[i] for i in valid])
    if len(valid) == len(points):
        return arr
    filled = np.stack(
        [np.interp(np.arange(len(points)), valid, x) for x in arr.reshape(len(arr), -1).T],
        axis=-1,
    )
    return filled.reshape(len(points), *arr.shape[1:]).astype(np.float32)


def quality(points):
    size = np.linalg.norm(points[:, 2] - points[:, 5], axis=1)
    if np.percentile(size, 20) < 56:
        raise ValueError("面部过小，请靠近摄像头")
    gap = np.linalg.norm(points[:, 10] - points[:, 11], axis=1) / size
    width = np.linalg.norm(points[:, 6] - points[:, 7], axis=1) / size
    jaw = np.linalg.norm(points[:, 8] - points[:, 9], axis=1) / size
    activity = max(np.percentile(v, 95) - np.percentile(v, 5) for v in (gap, width, jaw))
    return float(activity)


class Tracker:
    def __init__(self, folder):
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(Path(folder) / "face_landmarker.task")
            ),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=2,
            min_face_detection_confidence=0.55,
            min_face_presence_confidence=0.55,
        )
        self.tracker = vision.FaceLandmarker.create_from_options(options)
        self.clock = 0

    def close(self):
        self.tracker.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def locate(self, frame):
        h, w = frame.shape[:2]
        self.clock += 40
        pixel = self.mp.Image(
            image_format=self.mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        )
        found = self.tracker.detect_for_video(pixel, self.clock).face_landmarks
        if len(found) > 1:
            raise ValueError("检测到多人，请仅让自己入镜")
        if not found:
            return None
        points = np.array([(found[0][i].x * w, found[0][i].y * h) for i in INDICES], np.float32)
        if np.any(points[6:] < [2, 2]) or np.any(points[6:] > [w - 2, h - 2]):
            return None
        return points

    def crop(self, frames, fps, reject_static=True):
        if not np.isfinite(fps) or fps < 8 or fps > 240:
            raise ValueError("帧率无效或过低")
        self.clock += 1500
        gray = []
        points = []
        next_id = 0
        for j, frame in enumerate(frames):
            if j >= int(fps * 30):
                raise ValueError("每段请控制在 30 秒内")
            if j < round(next_id * fps / 25):
                continue
            next_id += 1
            if max(frame.shape[:2]) > 960:
                ratio = 960 / max(frame.shape[:2])
                frame = cv2.resize(frame, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)
            points.append(self.locate(frame))
            gray.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        if len(gray) < 6:
            raise ValueError("视频太短，请做出完整口型")
        p = interpolate(points)
        movement = quality(p)
        if reject_static and movement < 0.032:
            raise ValueError("没有检测到足够的发音动作")
        out = np.stack(
            [
                cv2.warpAffine(img, transform(p, k), (96, 96), borderMode=cv2.BORDER_REPLICATE)
                for k, img in enumerate(gray)
            ]
        )
        return resample(out, min(fps, 25)), {
            "tracked": round(sum(x is not None for x in points) / len(gray), 3),
            "movement": round(movement, 4),
        }

    def video(self, path, reject_static=True):
        if not Path(path).is_file():
            raise ValueError("请指定本地视频")
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened():
                raise ValueError("打不开视频")

            def frames():
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    yield frame

            return self.crop(frames(), cap.get(cv2.CAP_PROP_FPS), reject_static)
        finally:
            cap.release()
