import struct
import unittest

import cv2
import numpy as np
import torch
from mochi.face import ANCHORS, Tracker, interpolate, quality, transform
from mochi.lab import unpack_frames
from mochi.recognize import transcribe
from mochi.support import supported, token_support
from mochi.video import prepare, resample


def packet(ms, value=127):
    ok, buf = cv2.imencode(".jpg", np.full((12, 16, 3), value, dtype=np.uint8))
    assert ok
    return struct.pack("<II", ms, len(buf)) + buf.tobytes()


class CameraTests(unittest.TestCase):
    def test_timestamps(self):
        frames = list(
            unpack_frames(
                b"".join(
                    packet(t, t // 2) for t in (0, 47, 80, 116, 159, 202, 246, 280, 317, 360, 406)
                )
            )
        )
        self.assertEqual(len(frames), 11)
        self.assertEqual(frames[0].shape, (12, 16, 3))
        self.assertLess(abs(float(frames[5].mean()) - 101), 2)

    def test_corrupt_and_interrupted(self):
        ok = b"".join(packet(t) for t in range(0, 401, 40))
        for raw in (
            b"",
            packet(0),
            ok[:-3],
            ok + packet(400),
            ok + packet(752),
            ok + packet(13500),
            struct.pack("<II", 0, 10000001) + b"0" * 15,
        ):
            with self.assertRaises(ValueError):
                list(unpack_frames(raw))
        broken = b"".join(struct.pack("<II", v, 120) + b"x" * 120 for v in range(0, 401, 40))
        with self.assertRaises(ValueError):
            list(unpack_frames(broken))

    def test_video_rate_and_88_crop(self):
        x = np.arange(30 * 96 * 96, dtype="uint8").reshape(30, 96, 96)
        self.assertEqual(resample(x, 30).shape, (25, 96, 96))
        self.assertEqual(resample(x, 15).shape, (50, 96, 96))
        self.assertTrue(np.array_equal(resample(x, 25), x))
        for rate in (0, float("inf"), float("nan"), 2, 500):
            with self.assertRaises(ValueError):
                resample(x, rate)
        inp = prepare(x, "cpu")
        self.assertEqual(inp.shape, (30, 88, 88))
        self.assertAlmostEqual(
            inp[4, 5, 6].item(), (float(x[4, 9, 10]) / 255.0 - 0.421) / 0.165, places=5
        )

    def test_tracking_dropouts(self):
        arr = np.arange(16, dtype=np.float32).reshape(8, 2)
        points = [arr + i for i in range(20)]
        points[8] = points[9] = None
        filled = interpolate(points)
        self.assertTrue(np.allclose(filled[9], arr + 9))
        with self.assertRaises(ValueError):
            interpolate([None] * 8 + points)
        with self.assertRaises(ValueError):
            interpolate([arr] * 20 + [None] * 7 + [arr] * 20)

    def test_reject_static_and_far(self):
        points = (
            np.vstack([ANCHORS, [[0, -3], [0, 3], [0, -1], [0, 1], [-16, 0], [16, 0]]]).astype(
                np.float32
            )
            + 90
        )
        samples = np.repeat(points[None], 25, axis=0)
        self.assertAlmostEqual(quality(samples), 0)
        with self.assertRaises(ValueError):
            quality(samples * 0.4)
        xy = transform(samples, 7) @ np.array([90, 90, 1])
        np.testing.assert_allclose(xy, [47.5, 47.5], atol=0.01)
        tracker = Tracker.__new__(Tracker)
        tracker.clock = 0
        tracker.locate = lambda f: points
        with self.assertRaisesRegex(ValueError, "发音动作"):
            tracker.crop([np.zeros((180, 180, 3), np.uint8)] * 25, 25)
        samples[8:20, 11, 1] += 10
        self.assertGreater(quality(samples), 0.032)


class FakeDecoder:
    def run(self, ids):
        y = torch.full((1, ids.size(1), 5), -15.0)
        y[..., 2] = 0
        return y, None


class Fake:
    tokens = ("", "□", "你", "好", "")
    eos = 4

    def decoder(self, h, reverse=False):
        return FakeDecoder()

    def ctc(self, h):
        return h

    def text(self, s):
        return "".join(self.tokens[t] for t in s)

    def greedy(self, y):
        return [i for i in y.argmax(-1).unique_consecutive().tolist() if i not in (0, 4)]


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)

    def test_repeat_and_veto(self):
        h = torch.full((1, 5, 5), -20.0)
        h[0, [0, 2, 4], 0] = 0
        h[0, [1, 3], 2] = 0
        support = token_support(Fake(), h, (2, 2))
        self.assertEqual(len(support), 2)
        self.assertTrue(all(v > -0.01 for triple in support for v in triple))
        self.assertEqual(supported(Fake(), h, (2, 2), [True, False], h[0]), "你□")
        self.assertEqual(supported(Fake(), h, (2, 3), [True, True], h[0]), "你□")

    def test_no_information(self):
        h = torch.zeros((1, 8, 5))
        h[..., 0] = 100
        self.assertEqual(transcribe(Fake(), h)["state"], "uncertain")
        self.assertEqual(supported(Fake(), h, (2,), [False], h[0]), "□")
