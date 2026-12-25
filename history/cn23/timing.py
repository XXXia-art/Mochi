"""Timestamp resampling and a geometric activity gate. Does not inspect audio."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

FPS = 25
MAX_FRAMES = 749
GAP_SECONDS = 0.160


class FrameGrid:
    """Nearest observed frame at each 40 ms tick. Do not span camera stalls."""

    def __init__(self):
        self.next = 0
        self.prev = None
        self.time = None
        self.gaps = 0

    def push(self, t, frame):
        if not math.isfinite(t) or t < 0 or (self.time is not None and t < self.time):
            raise ValueError("时间戳必须非负且单调")
        if self.time is not None and t - self.time > GAP_SECONDS + 1e-8:
            self.gaps += 1
            self.next = max(self.next, round(t * FPS))
            yield self.next, None
            # A fresh preview frame lets Q/Esc work even on a stalled device.
            yield self.next, frame
            self.next += 1
            self.time, self.prev = t, frame
            return
        while self.next <= t * FPS + 1e-8:
            when = self.next / FPS
            use_prev = self.prev is not None and when - self.time <= t - when
            yield self.next, self.prev if use_prev else frame
            self.next += 1
        self.time, self.prev = t, frame

    def finish(self, end_time):
        """Hold a file's last frame only until its presentation interval ends."""
        if self.prev is None:
            return
        while self.next < min(end_time, self.time + GAP_SECONDS) * FPS - 1e-8:
            yield self.next, self.prev
            self.next += 1


@dataclass
class Clip:
    start: int
    roi: np.ndarray
    reason: str

    @property
    def end(self):
        return self.start + len(self.roi)


class MotionGate:
    """Motion score = largest recent excursion in eye-distance units.

    A trimmed range suppresses isolated landmark glitches. Start and stop
    thresholds differ so small articulations don't repeatedly cut a phrase.
    """

    def __init__(
        self,
        threshold=0.030,
        pre=8,
        hang=12,
        tail=4,
        min_frames=8,
        max_frames=MAX_FRAMES,
    ):
        if not (
            0 < threshold < 1
            and 0 <= tail <= hang
            and pre >= 3
            and 4 <= min_frames <= max_frames <= MAX_FRAMES
            and pre < max_frames
        ):
            raise ValueError("活动检测参数超出范围")
        self.threshold = threshold
        self.hang = hang
        self.tail = tail
        self.min_frames = min_frames
        self.max_frames = max_frames
        self.history = deque(maxlen=pre)
        self.motion = deque(maxlen=6)
        self.reset()

    @property
    def active(self):
        return bool(self.buffer)

    def reset(self):
        self.history.clear()
        self.motion.clear()
        self.buffer = []
        self.prev = None
        self.hits = 0
        self.quiet = 0
        self.score = 0.0

    def push(self, tick, obs):
        if self.prev is not None and tick != self.prev + 1:
            self.reset()
        self.prev = tick
        self.motion.append(obs.shape)
        if len(self.motion) >= 4:
            values = np.asarray(self.motion)
            ordered = np.sort(values, axis=0)
            self.score = float(np.max(ordered[-2] - ordered[1]))
            # A single jump between two static views is not an utterance.
            changes = np.abs(np.diff(values, axis=0)).max(axis=1)
            if not self.active and np.count_nonzero(changes > 0.1 * self.threshold) < 2:
                self.score = 0.0
        if not self.active:
            self.history.append((tick, obs.rgb))
            self.hits = self.hits + 1 if self.score >= self.threshold else 0
            if self.hits >= 2:
                self.buffer = list(self.history)
                self.history.clear()
            return None
        self.buffer.append((tick, obs.rgb))
        self.quiet = self.quiet + 1 if self.score < self.threshold * 0.55 else 0
        if self.quiet >= self.hang:
            drop = self.hang - self.tail
            if drop:
                del self.buffer[-drop:]
            return self.finish("quiet")
        if len(self.buffer) >= self.max_frames:
            # Preserve motion history for the next segment, but do not
            # duplicate the last frames or carry the previous clip's onset.
            result = Clip(
                self.buffer[0][0], np.stack([x for _, x in self.buffer]), "limit"
            )
            self.buffer = []
            self.hits = 0
            self.quiet = 0
            return result
        return None

    def finish(self, reason="eof"):
        result = None
        if len(self.buffer) >= self.min_frames:
            result = Clip(
                self.buffer[0][0], np.stack([x for _, x in self.buffer]), reason
            )
        self.reset()
        return result
