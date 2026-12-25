"""MediaPipe face mesh to the upstream CNVSRC 2023 mouth crop."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from assets import FACE, check, use_repo

# Approximate semantic matches, not a detector-equivalence claim.
# Only the listed 68-point indices are consumed with window_margin=1.
STABLE_68 = (28, 33, 36, 39, 42, 45, 48, 54)
ANCHORS_MP = (195, 2, 33, 133, 362, 263, 61, 291)
LIPS_MP = (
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


class TrackingLost(ValueError):
    """Discard the current segment on an observed tracking discontinuity."""


@dataclass
class Observation:
    rgb: np.ndarray
    shape: np.ndarray


def to_68(xy):
    pts = np.zeros((68, 2), dtype=np.float64)
    pts[list(STABLE_68)] = xy[list(ANCHORS_MP)]
    pts[48:68] = xy[list(LIPS_MP)]
    return pts


def mouth_shape(p):
    # Normalizing by the interocular distance removes global scale.
    # Distance also removes in-plane translation and roll.
    def d(a, b):
        return np.linalg.norm(p[a] - p[b])

    scale = d(36, 45)
    if not np.isfinite(scale) or scale < 42:
        raise TrackingLost("Move closer")
    return np.array([d(62, 66), d(51, 57), d(48, 54), d(61, 67), d(63, 65)]) / scale


class Aligner:
    def __init__(self):
        use_repo()
        from preparation.video_process import VideoProcess, cut_patch

        self.pipeline = VideoProcess(convert_gray=False, window_margin=1)
        self.cut = cut_patch

    def align_rgb(self, rgb, landmarks):
        p = landmarks
        if p.shape != (68, 2) or not np.isfinite(p).all():
            raise TrackingLost("Invalid landmarks")
        shape = mouth_shape(p)
        if not 0.17 < shape[2] < 1.15:
            raise TrackingLost("Face the camera")
        h, w = rgb.shape[:2]
        required = p[list(STABLE_68[:6]) + list(range(48, 68))]
        if np.any(required < 1) or np.any(required >= [w - 1, h - 1]):
            raise TrackingLost("Move into view")
        # With the official extraction setting (window_margin=1), the
        # averaging window contains only the current frame.
        try:
            face, aligned = self.pipeline.affine_transform(
                rgb, p, self.pipeline.reference, grayscale=False
            )
            crop = self.cut(face, aligned[48:68], 48, 48)
        except (cv2.error, OverflowError, TypeError) as error:
            raise TrackingLost("Unstable alignment") from error
        if crop.shape != (96, 96, 3) or crop.dtype != np.uint8:
            raise TrackingLost("Invalid crop")
        return Observation(crop, shape)


class Tracker:
    def __init__(self):
        check(FACE)
        self.aligner = Aligner()
        import mediapipe as mp

        self.mp = mp
        vision = mp.tasks.vision
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(FACE)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=2,
            min_face_detection_confidence=0.55,
            min_face_presence_confidence=0.55,
            min_tracking_confidence=0.5,
        )
        self.detector = vision.FaceLandmarker.create_from_options(options)
        self.reset()

    def reset(self):
        self.prev_pose = None
        self.prev_thumb = None

    def continuity(self, pts, bgr):
        # No identification. Discard on a large translation, scale change,
        # or scene cut. Keep only the previous low-resolution luma in RAM.
        mid = (pts[36] + pts[45]) / 2
        width = np.linalg.norm(pts[36] - pts[45])
        thumb = cv2.cvtColor(
            cv2.resize(bgr, (24, 18), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY
        )
        if self.prev_pose is not None:
            center, size = self.prev_pose
            if (
                np.linalg.norm(mid - center) > size * 0.6
                or not 0.7 <= width / size <= 1.4
                or cv2.absdiff(thumb, self.prev_thumb).mean() > 45
            ):
                self.reset()
                raise TrackingLost("Scene changed")
        self.prev_pose = (mid, width)
        self.prev_thumb = thumb

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.detector.close()

    def process(self, bgr, time_ms):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        frame = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = self.detector.detect_for_video(frame, int(time_ms)).face_landmarks
        if len(result) != 1:
            self.reset()
            raise TrackingLost("One face only" if result else "No face")
        h, w = rgb.shape[:2]
        xy = np.array([(p.x * w, p.y * h) for p in result[0]], dtype=np.float64)
        pts = to_68(xy)
        try:
            obs = self.aligner.align_rgb(rgb, pts)
            self.continuity(pts, bgr)
            return obs
        except TrackingLost:
            self.reset()
            raise
