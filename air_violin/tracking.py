"""Convert unmirrored screen landmarks to a scale-independent player frame."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations
from math import acos, degrees, hypot, isfinite


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def __add__(self, other: Point) -> Point:
        return Point(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Point) -> Point:
        return Point(self.x - other.x, self.y - other.y)

    def __mul__(self, scale: float) -> Point:
        return Point(self.x * scale, self.y * scale)

    def dot(self, other: Point) -> float:
        return self.x * other.x + self.y * other.y

    @property
    def norm(self) -> float:
        return hypot(self.x, self.y)

    @property
    def cross_axis(self) -> Point:
        return Point(-self.y, self.x)


@dataclass(frozen=True)
class BodyFrame:
    origin: Point
    along: Point
    down: Point
    scale: float
    aspect: float

    def project(self, point: Point) -> Point:
        delta = (point - self.origin) * (1 / self.scale)
        return Point(delta.dot(self.along), delta.dot(self.down))

    def screen(self, point: Point, mirror: bool = False) -> Point:
        p = self.origin + (self.along * point.x + self.down * point.y) * self.scale
        x = p.x / self.aspect
        return Point(1 - x if mirror else x, p.y)


@dataclass(frozen=True)
class Finger:
    tip: Point
    curl: float


@dataclass(frozen=True)
class Observation:
    body: BodyFrame
    fingers: tuple[Finger, ...]
    finger_palm: Point
    finger_width: float
    bow: Point
    bow_elbow: Point
    grip: float
    confidence: float


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return min(high, max(low, value))


def _point(lm, aspect: float) -> Point:
    return Point(lm.x * aspect, lm.y)


def _valid(lm) -> bool:
    return (-0.22 <= lm.x <= 1.22) and (-0.22 <= lm.y <= 1.22)


def _curl(base: Point, joint: Point, tip: Point) -> float:
    a, b = base - joint, tip - joint
    if a.norm * b.norm < 1e-7:
        return 0.0
    angle = degrees(acos(clamp(a.dot(b) / (a.norm * b.norm), -1.0, 1.0)))
    return clamp((176 - angle) / 95)


def sample(frame, *, left_handed: bool = False) -> Observation | None:
    """Assign hand roles by anatomical pose wrists, not image order or mirror labels.

    Reject ambiguous pairings rather than allow swapped notes under occlusion.
    Pose visibility and assignment residuals are evidence, not a depth estimate.
    """
    pose = frame.pose
    if pose is None or len(pose) < 17 or len(frame.hands) < 2 or not frame.height:
        return None
    if not all(_valid(pose[i]) for i in range(11, 17)):
        return None
    visibility = min(getattr(pose[i], "visibility", 1.0) or 0.0 for i in range(11, 17))
    if not isfinite(visibility) or visibility < 0.45:
        return None
    aspect = frame.width / frame.height
    shoulders = [_point(pose[i], aspect) for i in (11, 12)]
    f, b = (1, 0) if left_handed else (0, 1)
    shoulder_axis = shoulders[f] - shoulders[b]
    span = shoulder_axis.norm
    if span < 0.105 or abs(shoulder_axis.x) < span * 0.5:
        return None
    along = shoulder_axis * (1 / span)
    down = along.cross_axis * (1 if along.x >= 0 else -1)
    body = BodyFrame((shoulders[0] + shoulders[1]) * 0.5, along, down, span, aspect)
    hands = [[body.project(_point(lm, aspect)) for lm in hand] for hand in frame.hands
             if len(hand) == 21 and all(_valid(lm) for lm in hand)]
    if len(hands) < 2:
        return None
    wrists = [body.project(_point(pose[i], aspect)) for i in (15 + f, 15 + b)]
    costs = sorted(((hands[i][0] - wrists[0]).norm + (hands[j][0] - wrists[1]).norm, i, j)
                   for i, j in permutations(range(len(hands)), 2))
    cost, i, j = costs[0]
    if costs[1][0] - cost < 0.14:
        return None
    finger, bow = hands[i], hands[j]
    if max((finger[0] - wrists[0]).norm, (bow[0] - wrists[1]).norm) > 0.42:
        return None
    width, bow_width = (finger[5] - finger[17]).norm, (bow[5] - bow[17]).norm
    if not (0.035 < width < 0.7 and 0.035 < bow_width < 0.7):
        return None
    grip = (bow[4] - bow[8]).norm / bow_width
    fingers = tuple(Finger(finger[k + 3], _curl(finger[k], finger[k + 1], finger[k + 3]))
                    for k in (5, 9, 13, 17))
    return Observation(body, fingers, (finger[5] + finger[17]) * 0.5, width,
                       (bow[0] + bow[9]) * 0.5, body.project(_point(pose[13 + b], aspect)),
                       grip, clamp(0.64 * visibility + 0.36 * (1 - cost / 0.84)))
