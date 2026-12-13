"""Personal fingerboard, grip, stroke and four bow-string lane references."""

from dataclasses import astuple, dataclass, fields
from math import isfinite
from statistics import median

from .tracking import Observation, Point

STEPS = (
    ("Nut", "Hold the fingerboard index tip over the far end of the invisible neck. Keep a gentle curve."),
    ("Octave", "Slide that tip toward your shoulder by a comfortable distance; this is the octave."),
    ("Bow start", "Make an invisible bow grip. Hold it at one end of a comfortable bow stroke."),
    ("Bow end", "Move the same grip to the other end of the stroke without changing string height."),
    ("G string", "Hold the grip near mid-stroke at one edge of your string-crossing range."),
    ("D string", "Shift toward the other edge by one small step, across the stroke axis."),
    ("A string", "Shift one more step in the same direction; keep the elbow visible."),
    ("E string", "Reach the other edge. Each string needs a different grip position across the bow stroke."),
)


@dataclass(frozen=True)
class Capture:
    tip: Point
    bow: Point
    grip: float
    width: float


@dataclass(frozen=True)
class Calibration:
    nut: Point
    bridge: Point
    bow_origin: Point
    bow_axis: Point
    cross_axis: Point
    lanes: tuple[float, ...]
    half_stroke: float
    grip: float
    finger_width: float

    @property
    def board_axis(self) -> Point:
        return (self.bridge - self.nut) * (1 / self.length)

    @property
    def length(self) -> float:
        return (self.bridge - self.nut).norm

    @property
    def string_spacing(self) -> float:
        return self.finger_width * 0.14

    @property
    def lane_spacing(self) -> float:
        return min(b - a for a, b in zip(self.lanes, self.lanes[1:]))

    def board_point(self, fraction: float, string: int) -> Point:
        return (self.nut + (self.bridge - self.nut) * fraction
                + self.board_axis.cross_axis * ((string - 1.5) * self.string_spacing))

    def to_json(self) -> dict:
        raw = astuple(self)
        return dict(zip((field.name for field in fields(self)), raw))

    @classmethod
    def from_json(cls, value: dict) -> "Calibration":
        keys = [field.name for field in fields(cls)]
        points = [Point(*(float(v) for v in value[key])) for key in keys[:5]]
        lanes = tuple(float(v) for v in value["lanes"])
        scalars = [float(value[key]) for key in keys[6:]]
        c = cls(*points, lanes, *scalars)
        numbers = [v for p in points for v in (p.x, p.y)] + list(lanes) + scalars
        if (not all(isfinite(v) and abs(v) < 20 for v in numbers)
                or len(lanes) != 4 or c.lane_spacing < 0.066 or c.length < 0.22
                or not (0.95 < c.bow_axis.norm < 1.05 and 0.95 < c.cross_axis.norm < 1.05)
                or abs(c.bow_axis.dot(c.cross_axis)) > 0.05
                or not (0.17 <= c.half_stroke <= 2.0 and 0.035 < c.finger_width < 0.7)
                or not (0 <= c.grip < 4)):
            raise ValueError("Invalid calibration geometry; recalibrate.")
        return c


def capture(window: list[Observation]) -> Capture:
    if len(window) < 8 or min(o.confidence for o in window) < 0.56:
        raise ValueError("Hold both hands and elbows visibly in frame until tracking is steady.")
    tip = Point(median(o.fingers[0].tip.x for o in window), median(o.fingers[0].tip.y for o in window))
    bow = Point(median(o.bow.x for o in window), median(o.bow.y for o in window))
    if max(max((o.fingers[0].tip - tip).norm, (o.bow - bow).norm) for o in window) > 0.095:
        raise ValueError("Hold still for a moment before capturing this position.")
    return Capture(tip, bow, median(o.grip for o in window), median(o.finger_width for o in window))


def make_calibration(values: list[Capture]) -> Calibration:
    if len(values) != len(STEPS):
        raise ValueError("Capture all eight positions first.")
    nut, octave, start, end, *strings = values
    length = (octave.tip - nut.tip).norm
    if not 0.11 <= length <= 0.80:
        raise ValueError("Nut and octave are too close or too far apart. Retake those positions.")
    stroke = end.bow - start.bow
    if not 0.34 <= stroke.norm <= 4:
        raise ValueError("Retake the bow ends with a longer, comfortable stroke.")
    axis = stroke * (1 / stroke.norm)
    across = axis.cross_axis
    if (strings[-1].bow - strings[0].bow).dot(across) < 0:
        across = across * -1
    center = (start.bow + end.bow) * 0.5
    lanes = tuple((s.bow - center).dot(across) for s in strings)
    if min(b - a for a, b in zip(lanes, lanes[1:])) < 0.066:
        raise ValueError("G, D, A and E need four ordered, clearly separated positions across the stroke.")
    if abs(sum(lanes) / 4) > 0.65:
        raise ValueError("Keep the four string positions close to the calibrated bow stroke.")
    if any(abs((s.bow - center).dot(axis)) > stroke.norm * 0.58 for s in strings):
        raise ValueError("Capture the strings near the middle of the calibrated stroke.")
    calibration = Calibration(nut.tip, nut.tip + (octave.tip - nut.tip) * 2, center, axis, across,
                              lanes, stroke.norm * 0.5, median(s.grip for s in [start, end, *strings]),
                              median([nut.width, octave.width]))
    return Calibration.from_json(calibration.to_json())
