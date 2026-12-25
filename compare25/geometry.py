"""Separate geometry-only test. Same MediaPipe points, time grid, grayscale and Mochi model.
Uses upstream VSR VideoProcess, *not* the upstream RetinaFace/FAN landmark detector.
"""

from pathlib import Path
import json
import numpy as np
import cv2
from preparation.video_process import VideoProcess
from mochi.face import Tracker, INDICES
from mochi.video import read_crops
from mochi.recognize import Reader
from mochi.resources import check
from stream import planned

STABLE = (28, 33, 36, 39, 42, 45, 48, 54)
LIPS = (
    61,
    39,
    37,
    0,
    267,
    269,
    291,
    405,
    314,
    17,
    84,
    181,
    78,
    82,
    13,
    312,
    308,
    317,
    14,
    87,
)


class Capture:
    def __init__(self, detector):
        self.detector = detector
        self.points = []
        self.gray = []

    def close(self):
        self.detector.close()

    def detect_for_video(self, frame, ms):
        result = self.detector.detect_for_video(frame, ms)
        rgb = frame.numpy_view()
        self.gray.append(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        h, w = rgb.shape[:2]
        if len(result.face_landmarks) == 1:
            mesh = result.face_landmarks[0]
            xy = np.float32([(m.x * w, m.y * h) for m in mesh])
            pts = np.zeros((68, 2), np.float32)
            pts[list(STABLE)] = xy[list(INDICES[:8])]
            pts[48:68] = xy[list(LIPS)]
            self.points.append(pts)
        else:
            self.points.append(None)
        return result


def main():
    cv2.setNumThreads(1)
    check("../mochi_zh/models")
    pipeline = VideoProcess(convert_gray=False, window_margin=1)
    reader = Reader("../mochi_zh/models")
    out = Path("work/geometry")
    out.mkdir(exist_ok=True)
    for k, src in planned().items():
        dest = out / (k + ".json")
        if dest.is_file():
            continue
        with Tracker("../mochi_zh/models") as t:
            t.tracker = rec = Capture(t.tracker)
            base, info = t.video(src)
        assert np.array_equal(base, read_crops(Path("work/roi", k + ".avi"))), k
        assert all(x is not None for x in rec.points) and info["tracked"] == 1
        other = pipeline(rec.gray, rec.points)
        assert other.shape == base.shape and other.dtype == base.dtype
        result = reader.recognize(reader.features(other))
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {"geometry": result["text"], "frames": len(base)}, ensure_ascii=False
            )
        )
        tmp.replace(dest)
        print(k, len(base), flush=True)


if __name__ == "__main__":
    main()
