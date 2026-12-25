"""Unit and integration checks. No camera, audio, network, or human samples required."""

import argparse
import contextlib
import io
import itertools
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch
import torchvision.transforms as T

from assets import TEMPLATE, check
from camera import Session, parse_args, preview, run
from clips import load_clip, model_input, save_clip, validate
from mouth import (
    ANCHORS_MP,
    STABLE_68,
    Aligner,
    Observation,
    Tracker,
    TrackingLost,
    mouth_shape,
    to_68,
)
from timing import Clip, FrameGrid, MotionGate


def sample(x=0.0, k=0):
    return Observation(
        np.full((4, 4, 3), k % 256, np.uint8), np.array([x, 0.21, 0.61, x, x])
    )


def segment(seq, **kwargs):
    g = MotionGate(**kwargs)
    out = []
    for i, x in enumerate(seq):
        r = g.push(i, sample(x, i))
        if r:
            out.append(r)
    last = g.finish()
    if last:
        out.append(last)
    return out


class TimeTests(unittest.TestCase):
    def test_stream_rates(self):
        for fps in (10, 15, 24, 25, 30, 50, 60, 120):
            with self.subTest(fps=fps):
                grid = FrameGrid()
                out = []
                for i in range(2 * fps):
                    out.extend(grid.push(i / fps, i))
                out.extend(grid.finish(2.0))
                self.assertEqual([t for t, _ in out], list(range(50)))
                for tick, n in out:
                    # The first and last source observations have one-sided support.
                    self.assertLessEqual(abs(n / fps - tick / 25), 1 / fps + 1e-8)
                self.assertEqual(grid.gaps, 0)

    def test_camera_stall_has_boundary(self):
        g = FrameGrid()
        self.assertEqual(list(g.push(0, 8)), [(0, 8)])
        self.assertEqual(list(g.push(0.4, 9)), [(10, None), (10, 9)])
        self.assertEqual(g.gaps, 1)
        with self.assertRaises(ValueError):
            list(g.push(0.39, 0))

    def test_still_jitter_and_one_spike(self):
        self.assertEqual(segment([0.0] * 30 + [0.24] + [0.0] * 40), [])
        self.assertEqual(segment([0.001, 0.006, 0.012] * 30), [])

    def test_static_change(self):
        self.assertEqual(segment([0.5] * 40 + [0.6] * 40), [])

    def test_two_bursts_roll(self):
        burst = [0.01, 0.07, 0.14, 0.15, 0.08, 0.02] * 3
        seq = [0.0] * 30 + burst + [0.0] * 32 + burst + [0.0] * 36
        a, b = segment(seq)
        self.assertLessEqual(a.start, 30)
        self.assertGreaterEqual(a.end, 48)
        self.assertGreater(b.start, a.end)
        self.assertEqual((a.reason, b.reason), ("quiet", "quiet"))
        for c in (a, b):
            np.testing.assert_array_equal(c.roi[:, 0, 0, 0], np.arange(c.start, c.end))

    def test_eof_limit_and_no_reuse(self):
        out = segment([0.01, 0.10, 0.18, 0.10] * 35, max_frames=30)
        self.assertTrue(any(c.reason == "limit" for c in out))
        self.assertTrue(all(8 <= len(c.roi) <= 30 for c in out))
        self.assertTrue(all(a.end <= b.start for a, b in itertools.pairwise(out)))
        self.assertEqual(out[-1].reason, "eof")

    def test_reset_no_join(self):
        gate = MotionGate()
        for i in range(16):
            gate.push(i, sample(0.1 * (i % 3)))
        self.assertTrue(gate.active)
        gate.reset()
        for i in range(16, 30):
            self.assertIsNone(gate.push(i, sample(0)))
        self.assertIsNone(gate.finish())


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        check(TEMPLATE)
        cls.ref = np.load(TEMPLATE, allow_pickle=False)
        cls.align = Aligner()
        cls.img = np.random.default_rng(42).integers(
            1, 255, (256, 256, 3), dtype=np.uint8
        )

    def test_against_official_offline(self):
        coords = [self.ref, self.ref + [6, 10], self.ref * 0.89 + [3, 7]]
        baseline = self.align.pipeline(
            [self.img] * len(coords), [x.copy() for x in coords]
        )
        result = np.stack([self.align.align_rgb(self.img, p).rgb for p in coords])
        self.assertEqual(result.shape, (3, 96, 96, 3))
        np.testing.assert_array_equal(result, baseline)

    def test_anchor_order_and_lip_count(self):
        x = np.arange(478 * 2).reshape(478, 2)
        mapped = to_68(x)
        np.testing.assert_array_equal(mapped[list(STABLE_68)], x[list(ANCHORS_MP)])
        self.assertEqual(len(np.unique(mapped[48:68, 0])), 20)
        np.testing.assert_array_equal(mapped[[62, 66]], x[[13, 14]])

    def test_pose_only_invariant(self):
        rot = np.array([[0.8, 0.6], [-0.6, 0.8]])
        seq = []
        for i in range(18):
            p = (self.ref @ rot) * (1 + i / 40) + [i * 3, 4 * i]
            q = mouth_shape(p)
            np.testing.assert_allclose(q, mouth_shape(self.ref), atol=1e-8)
            seq.append(q[0])
        self.assertFalse(segment(seq))

    def test_bad_geometry(self):
        for p in [self.ref * 0.1, self.ref + 500, self.ref * np.nan]:
            with self.assertRaises(TrackingLost):
                self.align.align_rgb(self.img, p)

    def test_scene_discontinuity(self):
        tr = Tracker.__new__(Tracker)
        tr.reset()
        tr.continuity(self.ref, self.img)
        with self.assertRaises(TrackingLost):
            tr.continuity(self.ref + 75, self.img)
        tr.continuity(self.ref, self.img)
        with self.assertRaises(TrackingLost):
            tr.continuity(self.ref, np.zeros_like(self.img))

    def test_color_and_scaling(self):
        data = np.zeros((5, 96, 96, 3), dtype=np.uint8)
        data[0, :, :] = [255, 0, 0]
        data[1, :, :] = [0, 255, 0]
        data[2, :, :] = [0, 0, 255]
        data[3, 4:92, 4:92, :] = 255
        data[4] = self.img[:96, :96]
        actual = model_input(data)
        self.assertEqual(actual.dtype, torch.float32)
        self.assertEqual(tuple(actual.shape), (1, 5, 1, 88, 88))
        # predict.py lines 36-41,144-149.
        x = torch.from_numpy(data).permute(0, 3, 1, 2).contiguous() / 255.0
        ref = T.Normalize(0.421, 0.165)(T.Grayscale()(T.CenterCrop(88)(x)))
        torch.testing.assert_close(actual[0], ref, rtol=0, atol=0)
        np.testing.assert_allclose(
            actual[0, :4, 0, 0, 0].numpy(),
            (np.array([0.2989, 0.587, 0.114, 0.9999]) - 0.421) / 0.165,
            atol=1e-6,
        )

    def test_round_trip(self):
        rgb = np.repeat(self.img[None, :96, :96], 12, axis=0)
        with tempfile.TemporaryDirectory() as tmp:
            a = save_clip(tmp, Clip(2, rgb, "quiet"), "video")
            b = save_clip(tmp, Clip(2, rgb, "quiet"), "video")
            self.assertNotEqual(a, b)
            np.testing.assert_array_equal(load_clip(a), rgb)
            with np.load(a, allow_pickle=False) as f:
                self.assertEqual(
                    set(f.files),
                    {
                        "format",
                        "fps",
                        "source",
                        "start_tick",
                        "stop_tick",
                        "ended_by",
                        "roi_rgb",
                    },
                )
                self.assertEqual(int(f["fps"]), 25)
                self.assertEqual(int(f["stop_tick"]), 14)
            self.assertFalse(list(Path(tmp).glob("*.part")))
            with self.assertRaises(ValueError):
                validate(rgb.astype(np.float32))


class Capture(unittest.TestCase):
    def test_preview_no_persistence(self):
        self.assertIsNone(parse_args([]).out)
        bgr = np.zeros((480, 640, 3), np.uint8)
        with (
            patch("cv2.imshow") as show,
            patch("cv2.waitKey", return_value=ord("q")),
            patch("cv2.getWindowProperty", return_value=1),
        ):
            self.assertEqual(preview(bgr, sample(), "Ready", 0.0, 0, False), ord("q"))
            self.assertEqual(show.call_count, 1)
            self.assertEqual(bgr.max(), 0)

    def test_ten_fps_timed_end_and_cached_observations(self):
        with (
            patch("camera.Tracker") as tracker,
            patch("camera.cv2.VideoCapture") as camera,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            instance = tracker.return_value.__enter__.return_value
            instance.process.return_value = sample(0)
            cap = camera.return_value
            cap.isOpened.return_value = True
            cap.read.side_effect = [(True, object()) for _ in range(11)]
            cap.get.side_effect = [10.0] + [k * 100 for k in range(11)]
            opts = argparse.Namespace(
                headless=True,
                video=Path("mock.avi"),
                out=None,
                threshold=0.03,
                quiet_ms=480,
                seconds=1,
            )
            r = run(opts)
            cap.release.assert_called_once()
            self.assertEqual(r["ticks_25fps"], 25)
            self.assertEqual(instance.process.call_count, 10)
            self.assertEqual(r["clips"], 0)

    def test_slow_camera(self):
        with (
            patch("camera.Tracker") as tracker,
            patch("camera.cv2.VideoCapture") as camera,
            patch("camera.time.monotonic") as clock,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            instance = tracker.return_value.__enter__.return_value
            instance.process.side_effect = lambda frame, t: sample(
                0.06 * ((t // 80) % 3)
            )
            cap = camera.return_value
            cap.isOpened.return_value = True
            cap.read.side_effect = [(True, object()) for _ in range(51)]
            clock.side_effect = [k * 0.06 for k in range(51)]
            r = run(parse_args(["--camera", "0", "--headless", "--seconds", "3"]))
            self.assertEqual(r["gaps"], 0)
            self.assertEqual(r["ticks_25fps"], 75)
            self.assertEqual(r["detector_calls"], 50)
            self.assertEqual(r["clips"], 1)
            cap.release.assert_called_once()

    def test_loss_cancels_unfinished_clip(self):
        class Dummy:
            def process(self, frame, ms):
                if ms == 800:
                    raise TrackingLost("One face only")
                return sample(0.10 * ((ms // 40) % 3))

        opts = argparse.Namespace(
            out=None, headless=True, quiet_ms=480, threshold=0.030
        )
        s = Session(opts, Dummy())
        with (
            patch("camera.save_clip") as save,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            for i in range(39):
                s.step(i, object())
            s.emit(s.gate.finish())
            self.assertEqual(s.aborted, 1)
            self.assertEqual(s.clips, 1)
            self.assertEqual(s.lost["One face only"], 1)
            save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
