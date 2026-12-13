"""Background camera/inference worker publishing only its newest frame."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import cv2


@dataclass(frozen=True)
class TrackingSnapshot:
    sequence: int
    frame: object | None
    frame_time: float
    fps: float
    error: str | None = None


class TrackingWorker:
    """Keep slow webcam inference off the UI and audio callback threads.

    The single latest-frame slot bounds memory and favors responsiveness over
    queueing stale camera frames.
    """

    def __init__(self, capture, tracker, mirror: bool = True):
        self.capture = capture
        self.tracker = tracker
        self.mirror = mirror
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._snapshot = TrackingSnapshot(0, None, 0.0, 0.0)
        self._thread: threading.Thread | None = None
        self._fps = 0.0
        self._last_frame_time: float | None = None

    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="air-violin-vision", daemon=True)
        self._thread.start()

    def _publish(self, frame, timestamp: float, error: str | None = None):
        with self._lock:
            self._snapshot = TrackingSnapshot(
                sequence=self._snapshot.sequence + (1 if frame is not None else 0),
                frame=frame if frame is not None else self._snapshot.frame,
                frame_time=timestamp if frame is not None else self._snapshot.frame_time,
                fps=self._fps,
                error=error,
            )

    def _run(self):
        while not self._stop.is_set():
            try:
                ok, image = self.capture.read()
            except Exception as exc:
                self._publish(None, time.monotonic(), f"Camera read failed: {exc}")
                self._stop.wait(0.1)
                continue
            if not ok or image is None:
                self._publish(None, time.monotonic(), "Camera is not delivering frames")
                self._stop.wait(0.05)
                continue
            if self.mirror:
                image = cv2.flip(image, 1)
            now = time.monotonic()
            if self._last_frame_time is not None and now > self._last_frame_time:
                instantaneous = 1.0 / (now - self._last_frame_time)
                self._fps = instantaneous if self._fps <= 0 else 0.86 * self._fps + 0.14 * instantaneous
            self._last_frame_time = now
            try:
                result = self.tracker.process(image, int(now * 1000))
                self._publish(result, now)
            except Exception as exc:
                self._publish(None, now, f"Tracking failed: {exc}")
                self._stop.wait(0.05)

    def latest(self) -> TrackingSnapshot:
        with self._lock:
            return self._snapshot

    def stop(self, join_timeout: float = 1.5):
        self._stop.set()
        # Releasing the capture often interrupts a backend blocked in read().
        try:
            self.capture.release()
        except Exception:
            pass
        if self._thread is not None:
            self._thread.join(join_timeout)
            self._thread = None
