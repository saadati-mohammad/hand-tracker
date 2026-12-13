"""Background capture/inference and reproducible simulated landmarks for demos."""

from dataclasses import dataclass
from threading import Event, Thread
from time import monotonic

from .calibration import Calibration
from .tracking import BodyFrame, Finger, Observation, Point, sample


@dataclass(frozen=True)
class FrameState:
    time: float = -10.0
    image: object = None
    observation: Observation | None = None
    light: float | None = None
    fps: float = 0.
    processing_ms: float = 0.
    message: str = "Opening the camera…"


class CameraWorker:
    def __init__(self, index, left_handed, *, opener=None, factory=None):
        self.index = index
        self.left_handed = left_handed
        self.opener = opener
        self.factory = factory
        self.latest = FrameState()
        self.stop = Event()
        self.thread = Thread(target=self._run, name="Air Violin vision", daemon=True)

    def start(self):
        self.thread.start()

    def close(self):
        # Some native camera drivers block in read(); the UI never joins them.
        self.stop.set()

    def _run(self):
        import cv2
        from hand_tracker.capture import configure, open_camera
        from hand_tracker.models import Tracker

        tracker = None
        try:
            tracker = self.factory() if self.factory else Tracker(use_face=False)
            failures = 0
            while not self.stop.is_set():
                camera = None
                try:
                    camera = (self.opener or open_camera)(self.index)
                    configure(camera, 640, 480)
                    last = 0.
                    fps = 0.
                    while not self.stop.is_set():
                        ok, image = camera.read()
                        if not ok or image is None or not image.size:
                            raise RuntimeError("Camera stopped sending frames.")
                        now = monotonic()
                        frame = tracker.process(image, int(now * 1000))
                        observation = sample(frame, left_handed=self.left_handed)
                        light = float(image[::24, ::24].mean())
                        if last:
                            fps = 0.82 * fps + 0.18 / max(.001, now - last)
                        last = now
                        self.latest = FrameState(now, image, observation, light, fps,
                                                 1000 * (monotonic() - now), "")
                        failures = 0
                except Exception as exc:
                    failures += 1
                    self.latest = FrameState(message=f"Camera/tracking retry: {exc}")
                finally:
                    if camera is not None:
                        camera.release()
                self.stop.wait(min(3., 0.45 * (2 ** min(failures, 3))))
        except Exception as exc:
            self.latest = FrameState(message=f"Tracking unavailable: {exc}")
        finally:
            if tracker is not None:
                tracker.close()


DEMO_CAL = Calibration(Point(1.01, 0.15), Point(0.20, 0.41), Point(-0.16, 0.60),
                       Point(1., 0.), Point(0., 1.), (-0.30, -0.10, 0.10, 0.30), 0.53, 0.65, 0.22)


def demo_frame(now, t):
    from math import cos, pi, sin

    c = DEMO_CAL
    string = int(t / 3) % 4
    offset = (0, 2, 4, 5, 7, 5, 4, 2)[int(t / .43) % 8]
    offset += (0.12 * sin(t * 2 * pi * 5.2) if offset else 0.)
    x = 1 - 2 ** (-offset / 12)
    lead = c.board_point(x, string)
    body = BodyFrame(Point(.89, .51), Point(-1., 0.), Point(0., 1.), .37, 16 / 9)
    bow = c.bow_origin + Point(.47 * sin(t * 2 * pi / 1.43), c.lanes[string])
    fingers = (Finger(lead, .64 if offset else .05), *(Finger(lead + Point(0, .17), .08) for _ in range(3)))
    o = Observation(body, fingers, lead + Point(0, .1), .22, bow,
                    bow + Point(-.35, .29 + .06 * cos(t)), .65, .93)
    return FrameState(now, None, o, 127., 30., 0., "Simulated hands · no camera")
