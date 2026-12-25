"""Check the visual-only runtime and the desktop launcher without any downloads."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from unittest.mock import patch

import run
import start
from mochi.resources import FILES


class VisualOnlyTests(TestCase):
    def test_runtime_has_only_vision_assets(self):
        self.assertEqual(set(FILES), {"cn25.pth", "face_landmarker.task", "char_units.txt"})
        self.assertEqual(run.DEFAULT_THREADS, 1)
        with self.assertRaises(argparse.ArgumentTypeError):
            run.thread_count("0")

    def test_camera_defaults(self):
        with (
            patch.object(sys, "argv", ["start.py", "--offline"]),
            patch.object(start, "PY", Path(sys.executable)),
            patch.object(start, "run") as call,
        ):
            start.main()
            call.assert_called_once_with(
                "-u", "run.py", "--threads", 1, "lab", "--port", 17624, "--epochs", 5
            )

    def test_custom_thread_count(self):
        with (
            patch.object(sys, "argv", ["start.py", "--offline", "--threads", "2",
                                       "--samples", "test.zip"]),
            patch.object(start, "PY", Path(sys.executable)),
            patch.object(start, "run") as call,
        ):
            start.main()
            self.assertEqual(call.call_args.args[:5], ("-u", "run.py", "--threads", 2, "samples"))

    def test_cpu_pool_sizes_in_fresh_process(self):
        code = """
import run, json, os
run.configure_inference(run.DEFAULT_THREADS)
import torch, cv2
print(json.dumps([torch.get_num_threads(), torch.get_num_interop_threads(),
                  cv2.getNumThreads(), os.environ['OMP_WAIT_POLICY']]))
"""
        raw = subprocess.check_output(
            [sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1]
        )
        self.assertEqual(json.loads(raw), [1, 1, 1, "PASSIVE"])
