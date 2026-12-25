"""Read a local camera or a local video. Only --out enables saving mouth clips."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections import Counter
from pathlib import Path

import cv2

from clips import save_clip
from mouth import Tracker, TrackingLost
from timing import FPS, FrameGrid, MotionGate

WINDOW = "Mochi | CNVSRC 2023"


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="普通话无声口型 · 相机和自动切段。默认只预览，不写盘。"
    )
    source = p.add_mutually_exclusive_group()
    source.add_argument("--camera", type=int, default=0, help="本机摄像头编号，默认 0")
    source.add_argument("--video", type=Path, help="回放本地视频，仅处理图像")
    p.add_argument(
        "--out", type=Path, help="将每个有效片段保存到此目录，文件内只有嘴部及时间信息"
    )
    p.add_argument(
        "--headless", action="store_true", help="关闭预览，适用于本地文件测试"
    )
    p.add_argument("--seconds", type=float, help="限制总采集或输入视频时长")
    p.add_argument(
        "--threshold",
        type=float,
        default=0.030,
        help="相对眼距的运动阈值，默认 0.030，越低越灵敏",
    )
    p.add_argument(
        "--quiet-ms", type=int, default=480, help="连续低运动多久后切段，默认 480 毫秒"
    )
    a = p.parse_args(argv)
    if a.camera < 0 or a.video is not None and not a.video.is_file():
        p.error("请输入有效的摄像头编号或本地视频文件")
    if a.seconds is not None and (not math.isfinite(a.seconds) or a.seconds <= 0):
        p.error("--seconds 需要为正数")
    if a.headless and a.video is None and a.seconds is None:
        p.error("无窗口采集请用 --seconds 指定总时长")
    if not 0.001 <= a.threshold <= 0.5 or not 200 <= a.quiet_ms <= 3000:
        p.error("阈值范围为 0.001 到 0.5，停顿范围为 200 到 3000 毫秒")
    if a.out is not None and a.out.exists() and not a.out.is_dir():
        p.error("--out 需要指定文件夹")
    return a


def preview(bgr, obs, status, score, count, saving):
    ratio = 720 / bgr.shape[1]
    view = cv2.resize(bgr, (720, max(240, round(bgr.shape[0] * ratio))))
    h, w = view.shape[:2]
    if obs is not None:
        inset = cv2.resize(cv2.cvtColor(obs.rgb, cv2.COLOR_RGB2BGR), (144, 144))
        view[55:199, w - 156 : w - 12] = inset
    color = (102, 235, 130) if status == "ACTIVE" else (170, 210, 255)
    cv2.rectangle(view, (0, 0), (w, 42), (28, 24, 28), -1)
    cv2.rectangle(view, (0, h - 36), (w, h), (28, 24, 28), -1)
    state = "SAVING ROI" if saving else "PREVIEW ONLY"
    cv2.putText(
        view,
        f"{status}   Motion {score:.3f}   Clips {count}",
        (14, 28),
        0,
        0.65,
        color,
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        view,
        f"{state}    Q: finish    Esc: discard current and exit",
        (14, h - 12),
        0,
        0.55,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    cv2.imshow(WINDOW, view)
    key = cv2.waitKey(1) & 255
    if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
        return 27
    return key


class Session:
    def __init__(self, opts, tracker):
        self.opts = opts
        self.tracker = tracker
        self.gate = MotionGate(
            threshold=opts.threshold, hang=round(opts.quiet_ms * FPS / 1000)
        )
        self.total = 0
        self.tracked = 0
        self.clips = 0
        self.aborted = 0
        self.lost = Counter()
        self.previous_frame = None
        self.previous_result = None
        self.detections = 0

    def emit(self, clip):
        if clip is None:
            return
        self.clips += 1
        message = {
            "clip": self.clips,
            "start_s": clip.start / FPS,
            "stop_s": clip.end / FPS,
            "frames": len(clip.roi),
            "boundary": clip.reason,
        }
        if self.opts.out is not None:
            path = save_clip(
                self.opts.out, clip, "video" if self.opts.video else "camera"
            )
            message["file"] = str(path)
        print(json.dumps(message, ensure_ascii=False), flush=True)

    def abort(self):
        self.aborted += int(self.gate.active)
        self.gate.reset()

    def step(self, tick, bgr):
        if bgr is None:
            self.abort()
            self.previous_frame = self.previous_result = None
            self.tracker.reset()
            return None
        self.total += 1
        # Nearest-neighbour resampling can reuse the same capture buffer.
        # Run face detection once per unique observed frame, even on slow CPUs.
        repeated = bgr is self.previous_frame
        if repeated:
            obs, status = self.previous_result
        else:
            self.detections += 1
            try:
                obs = self.tracker.process(bgr, round(1000 * tick / FPS))
                status = "Ready"
            except TrackingLost as exc:
                obs, status = None, str(exc)
            self.previous_frame = bgr
            self.previous_result = (obs, status)
        if obs is None:
            self.abort()
            self.lost[status] += 1
        else:
            self.tracked += 1
            self.emit(self.gate.push(tick, obs))
            status = "ACTIVE" if self.gate.active else "Ready"
        if not self.opts.headless and not repeated:
            key = preview(
                bgr, obs, status, self.gate.score, self.clips, self.opts.out is not None
            )
            if key == 27:
                self.abort()
                return "cancel"
            if key in (ord("q"), ord("Q")):
                return "user"
        return None


def run(opts):
    cv2.setNumThreads(1)
    if not opts.headless and sys.platform == "linux" and not os.environ.get("DISPLAY"):
        raise OSError(
            "无图形显示。回放请使用 --headless，相机可用 --headless --seconds 10。"
        )
    is_file = opts.video is not None
    grid = FrameGrid()
    with Tracker() as tracker:
        stream = Session(opts, tracker)
        cap = cv2.VideoCapture(str(opts.video) if is_file else opts.camera)
        try:
            if not cap.isOpened():
                raise OSError(
                    "无法打开视频。请检查本地路径、摄像头编号、相机权限和占用情况。"
                )
            if is_file:
                fps = cap.get(cv2.CAP_PROP_FPS)
                if not math.isfinite(fps) or not 8 <= fps <= 240:
                    raise ValueError("需要 8 至 240 FPS 且带有有效时间信息的视频")
            else:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_FPS, FPS)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not opts.headless:
                cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
            print(
                "只读取图像。"
                + ("将保存嘴部片段。" if opts.out else "只预览，不保存。"),
                flush=True,
            )
            n = 0
            stop = None
            start = None
            last = -1.0
            origin = 0.0
            while not stop:
                ok, bgr = cap.read()
                now = time.monotonic()
                if not ok:
                    if n == 0 or not is_file:
                        raise OSError("没有读到有效画面，已丢弃未完成片段。")
                    end = last + 1 / fps
                    if opts.seconds is not None:
                        end = min(end, opts.seconds)
                    for tick, img in grid.finish(end):
                        stop = stream.step(tick, img)
                        if stop:
                            break
                    stop = stop or "eof"
                    break
                if start is None:
                    start = now
                if is_file:
                    pts = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                    if n == 0:
                        origin = pts if math.isfinite(pts) else 0.0
                    t = pts - origin
                    if not math.isfinite(t) or t <= last:
                        t = last + 1 / fps if n else 0.0
                else:
                    t = now - start
                if opts.seconds is not None and t >= opts.seconds:
                    for tick, img in grid.finish(opts.seconds):
                        stop = stream.step(tick, img)
                        if stop:
                            break
                    stop = stop or "duration"
                    break
                last = t
                n += 1
                for tick, img in grid.push(t, bgr):
                    stop = stream.step(tick, img)
                    if stop:
                        break
            if stop != "cancel":
                stream.emit(stream.gate.finish(stop))
            report = {
                "source_frames": n,
                "ticks_25fps": stream.total,
                "detector_calls": stream.detections,
                "tracked": stream.tracked,
                "gaps": grid.gaps,
                "aborted": stream.aborted,
                "clips": stream.clips,
                "tracking_failures": dict(stream.lost),
                "end": stop,
            }
            print(json.dumps(report, ensure_ascii=False), flush=True)
            if grid.gaps:
                print(
                    f"检测到 {grid.gaps} 次超长帧间隔，已分开处理。请检查摄像头和设备负载。",
                    file=sys.stderr,
                )
            if stream.tracked == 0 and stop != "cancel":
                raise ValueError("未取得有效单人口型，请正对镜头、确保光线充足。")
            return report
        finally:
            cap.release()
            if not opts.headless:
                cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        run(parse_args())
    except KeyboardInterrupt:
        raise SystemExit("已中止，未保存当前片段。")
    except (OSError, RuntimeError, ValueError, cv2.error) as exc:
        raise SystemExit(f"采集未完成，{exc}") from exc
