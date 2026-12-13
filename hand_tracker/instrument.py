"""Spatial fingerboard mapping and movement-based virtual bow interpretation.

This module works with MediaPipe-style hand landmarks but does not depend on
MediaPipe itself, so it is fully unit-testable with synthetic point objects.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from .calibration import CalibrationProfile, Vec2, virtual_bow_axis, virtual_fingerboard
from .practice import midi_name

VIOLIN_STRINGS = ("G", "D", "A", "E")
OPEN_STRING_MIDI = (55, 62, 69, 76)
TUNING_PRESETS = (
    ("Standard", (55, 62, 69, 76)),
    ("Down a tone", (53, 60, 67, 74)),
    ("E-flat", (55, 62, 69, 75)),
)
FINGER_LANDMARKS = {
    "index": (5, 6, 8),
    "middle": (9, 10, 12),
    "ring": (13, 14, 16),
    "pinky": (17, 18, 20),
}


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((float(midi) - 69.0) / 12.0))


def hz_to_midi(frequency: float) -> float:
    if frequency <= 0:
        raise ValueError("Frequency must be positive")
    return 69.0 + 12.0 * math.log2(frequency / 440.0)


def point_xy(point) -> Vec2:
    return float(point.x), float(point.y)


def _valid_hand(hand) -> bool:
    if hand is None or len(hand) < 21:
        return False
    try:
        return all(math.isfinite(float(hand[i].x)) and math.isfinite(float(hand[i].y)) for i in range(21))
    except (AttributeError, IndexError, TypeError, ValueError):
        return False


def hand_confidence(hand) -> float:
    if not _valid_hand(hand):
        return 0.0
    inside = sum(-0.05 <= float(p.x) <= 1.05 and -0.05 <= float(p.y) <= 1.05 for p in hand[:21])
    return inside / 21.0


def palm_center(hand) -> Vec2:
    points = [hand[i] for i in (0, 5, 9, 13, 17)]
    return (sum(float(p.x) for p in points) / len(points), sum(float(p.y) for p in points) / len(points))


def corrected_handedness(label: str, mirrored_input: bool = True) -> str:
    """MediaPipe assumes selfie-mirrored frames for its Left/Right labels."""
    label = label if label in ("Left", "Right") else ""
    if mirrored_input or not label:
        return label
    return "Right" if label == "Left" else "Left"


def hand_for_side(hands, labels, side: str, mirrored_input: bool = True):
    """Find a hand by the user's physical left/right side, not list order."""
    side = side.capitalize()
    for index, hand in enumerate(hands or ()):
        label = labels[index] if index < len(labels or ()) else ""
        if corrected_handedness(label, mirrored_input) == side and _valid_hand(hand):
            return hand
    return None


def violin_hand_side(handedness: str) -> str:
    return "Left" if handedness != "left" else "Right"


def bow_hand_side(handedness: str) -> str:
    return "Right" if handedness != "left" else "Left"


def _distance(a: Vec2, b: Vec2) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _unit_axis(start: Vec2, end: Vec2) -> tuple[float, float, float]:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return 1.0, 0.0, 1.0
    return dx / length, dy / length, length


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _angle_at(a, b, c) -> float:
    """2D joint angle in degrees; 180 degrees is a straight finger."""
    ax, ay = float(a.x) - float(b.x), float(a.y) - float(b.y)
    cx, cy = float(c.x) - float(b.x), float(c.y) - float(b.y)
    n1, n2 = math.hypot(ax, ay), math.hypot(cx, cy)
    if n1 < 1e-8 or n2 < 1e-8:
        return 180.0
    cosine = _clamp((ax * cx + ay * cy) / (n1 * n2), -1.0, 1.0)
    return math.degrees(math.acos(cosine))


@dataclass(frozen=True)
class FingerNote:
    midi: float
    frequency: float
    note_name: str
    string_index: int
    string_name: str
    finger: str
    confidence: float
    vibrato_cents: float = 0.0
    vibrato_rate: float = 5.0
    secondary_midi: float | None = None


@dataclass(frozen=True)
class BowMovement:
    active: bool = False
    direction: int = 0  # +1 is along the calibrated start -> end axis
    speed: float = 0.0  # normalized expression proxy in [0, 1]
    velocity: float = 0.0  # calibrated axis-lengths per second
    acceleration: float = 0.0
    pressure_proxy: float = 0.45
    confidence: float = 0.0


class VibratoEstimator:
    """Detect repeated pitch reversals and estimate a modest vibrato depth."""

    def __init__(self, window_s: float = 0.55):
        self.window_s = window_s
        self.samples: deque[tuple[float, float]] = deque(maxlen=48)
        self._finger: str | None = None

    def reset(self):
        self.samples.clear()
        self._finger = None

    def update(self, midi: float, now: float, finger: str) -> tuple[float, float]:
        if finger != self._finger:
            self.samples.clear()
            self._finger = finger
        self.samples.append((now, midi))
        while self.samples and now - self.samples[0][0] > self.window_s:
            self.samples.popleft()
        if len(self.samples) < 8:
            return 0.0, 5.0

        values = [value for _, value in self.samples]
        differences = [b - a for a, b in zip(values, values[1:])]
        signs = [1 if d > 0.025 else -1 if d < -0.025 else 0 for d in differences]
        significant = [sign for sign in signs if sign]
        turns = sum(a != b for a, b in zip(significant, significant[1:]))
        duration = max(self.samples[-1][0] - self.samples[0][0], 1e-3)
        if turns < 3 or duration < 0.16:
            return 0.0, 5.0
        amplitude_semitones = (max(values) - min(values)) / 2.0
        depth_cents = _clamp(amplitude_semitones * 100.0, 0.0, 45.0)
        rate = _clamp(turns / (2.0 * duration), 3.0, 8.0)
        return depth_cents, rate


class FingerboardInterpreter:
    """Map calibrated fingertip/string geometry to physically informed pitch."""

    def __init__(self, tuning_midi=OPEN_STRING_MIDI, max_position_ratio: float = 0.88):
        if len(tuning_midi) != 4:
            raise ValueError("Violin tuning must provide exactly four open-string MIDI notes")
        self.tuning_midi = tuple(float(note) for note in tuning_midi)
        self.max_position_ratio = _clamp(float(max_position_ratio), 0.5, 0.94)
        self.vibrato = VibratoEstimator()

    def set_tuning(self, midi_notes):
        if len(midi_notes) != 4:
            raise ValueError("Violin tuning must provide exactly four open-string MIDI notes")
        self.tuning_midi = tuple(float(note) for note in midi_notes)

    def _coordinates(self, point: Vec2, profile: CalibrationProfile):
        start, end, calibrated = virtual_fingerboard(profile)
        ux, uy, length = _unit_axis(start, end)
        vx, vy = -uy, ux
        dx, dy = point[0] - start[0], point[1] - start[1]
        along = dx * ux + dy * uy
        across = dx * vx + dy * vy
        spacing = max(length * 0.036, 0.004)
        # Four string centerlines are evenly spaced across the virtual neck.
        raw_index = (across / spacing) + 1.5
        string_index = int(_clamp(round(raw_index), 0, 3))
        string_offset = (string_index - 1.5) * spacing
        lateral_error = abs(across - string_offset)
        string_confidence = _clamp(1.0 - lateral_error / (spacing * 1.5), 0.0, 1.0)
        return along, string_index, string_confidence, length, calibrated

    def pitch_at(self, point: Vec2, string_index: int, profile: CalibrationProfile) -> float:
        start, end, _ = virtual_fingerboard(profile)
        ux, uy, length = _unit_axis(start, end)
        along = (point[0] - start[0]) * ux + (point[1] - start[1]) * uy
        ratio = _clamp(along / length, 0.0, self.max_position_ratio)
        # For a stopped string, f/f0 = L/(L-x). This yields the continuous,
        # non-equal-spaced semitone coordinate of an ideal string.
        semitones = -12.0 * math.log2(max(1.0 - ratio, 1e-6))
        return self.tuning_midi[string_index] + semitones

    def update(self, hand, profile: CalibrationProfile, now: float) -> FingerNote | None:
        if not _valid_hand(hand):
            self.vibrato.reset()
            return None
        confidence = hand_confidence(hand)
        candidates = []
        for finger, (mcp_i, pip_i, tip_i) in FINGER_LANDMARKS.items():
            tip = point_xy(hand[tip_i])
            along, string_index, string_confidence, length, calibrated = self._coordinates(tip, profile)
            angle = _angle_at(hand[mcp_i], hand[pip_i], hand[tip_i])
            bend = _clamp((164.0 - angle) / 52.0, 0.0, 1.0)
            in_range = -0.03 * length <= along <= 0.91 * length
            # A bent finger near a virtual string is the webcam-observable
            # contact proxy; actual string pressure is not available.
            contact = bend * string_confidence * (1.0 if in_range else 0.0)
            candidates.append((contact, finger, string_index, tip, calibrated))

        pressed = [item for item in candidates if item[0] >= 0.24]
        if pressed:
            best = max(pressed, key=lambda item: item[0])
            contact, finger, string_index, tip, calibrated = best
            midi = self.pitch_at(tip, string_index, profile)
            quality = confidence * (0.55 + 0.45 * contact)
            if not calibrated:
                quality *= 0.72
            secondary = None
            # A second note is only enabled with a complete, high-confidence
            # calibration and two distinct, clearly separated string contacts.
            extras = [
                item for item in pressed if item is not best and item[2] != string_index and item[0] >= 0.76
            ]
            if profile.fingerboard_ready and quality >= 0.88 and extras:
                second = max(extras, key=lambda item: item[0])
                secondary = self.pitch_at(second[3], second[2], profile)
        else:
            center = palm_center(hand)
            _along, string_index, string_confidence, _length, calibrated = self._coordinates(center, profile)
            midi = self.tuning_midi[string_index]
            finger = "open"
            quality = confidence * (0.48 + 0.22 * string_confidence)
            if not calibrated:
                quality *= 0.72
            secondary = None

        vibrato_cents, vibrato_rate = self.vibrato.update(midi, now, finger)
        rounded_name = midi_name(midi)
        return FingerNote(
            midi=midi,
            frequency=midi_to_hz(midi),
            note_name=rounded_name,
            string_index=string_index,
            string_name=VIOLIN_STRINGS[string_index],
            finger=finger,
            confidence=_clamp(quality, 0.0, 1.0),
            vibrato_cents=vibrato_cents,
            vibrato_rate=vibrato_rate,
            secondary_midi=secondary,
        )


class BowMotionTracker:
    """Estimate bow strokes from calibrated wrist motion, not inferred force."""

    def __init__(self, smoothing: float = 0.42, movement_threshold: float = 0.065):
        self.smoothing = _clamp(smoothing, 0.0, 0.95)
        self.movement_threshold = max(0.01, movement_threshold)
        self._last_position: float | None = None
        self._last_time: float | None = None
        self._speed = 0.0
        self._previous_speed = 0.0
        self._direction = 0
        self._last_motion_time: float | None = None

    def reset(self):
        self._last_position = None
        self._last_time = None
        self._speed = 0.0
        self._previous_speed = 0.0
        self._direction = 0
        self._last_motion_time = None

    def update(
        self, hand, profile: CalibrationProfile, now: float, pose=None, side: str = "Right"
    ) -> BowMovement:
        hand_ok = _valid_hand(hand)
        pose_index = 15 if side == "Left" else 16
        pose_point = None
        pose_confidence = 0.0
        if pose is not None and len(pose) > pose_index:
            landmark = pose[pose_index]
            visibility = float(getattr(landmark, "visibility", 1.0))
            if math.isfinite(visibility) and visibility >= 0.35:
                pose_point = point_xy(landmark)
                pose_confidence = _clamp(visibility, 0.0, 1.0) * 0.72
        if not hand_ok and pose_point is None:
            self.reset()
            return BowMovement()

        hand_point = point_xy(hand[0]) if hand_ok else None
        if hand_point is not None and pose_point is not None:
            wrist = (0.78 * hand_point[0] + 0.22 * pose_point[0], 0.78 * hand_point[1] + 0.22 * pose_point[1])
        else:
            wrist = hand_point or pose_point
        start, end, calibrated = virtual_bow_axis(profile)
        ux, uy, axis_length = _unit_axis(start, end)
        position = wrist[0] * ux + wrist[1] * uy
        confidence = hand_confidence(hand) if hand_ok else pose_confidence
        if hand_ok and pose_point is not None:
            confidence = min(1.0, 0.82 * confidence + 0.18 * pose_confidence)
        if not calibrated:
            confidence *= 0.70

        if self._last_time is None or self._last_position is None:
            self._last_time = now
            self._last_position = position
            return BowMovement(confidence=confidence)

        dt = now - self._last_time
        if dt <= 0.0 or dt > 0.45:
            self._last_time = now
            self._last_position = position
            self._speed = 0.0
            self._previous_speed = 0.0
            return BowMovement(confidence=confidence)

        delta = position - self._last_position
        velocity = abs(delta) / max(axis_length, 1e-6) / dt
        raw_direction = 1 if delta > 0 else -1 if delta < 0 else 0
        self._previous_speed = self._speed
        self._speed = self.smoothing * self._speed + (1.0 - self.smoothing) * velocity
        if abs(delta) / max(axis_length, 1e-6) >= 0.0025 and raw_direction:
            self._direction = raw_direction

        # Thumb-index distance is a grip/expression proxy only. It is not force.
        try:
            palm_width = max(_distance(point_xy(hand[5]), point_xy(hand[17])), 1e-5)
            pinch_ratio = _distance(point_xy(hand[4]), point_xy(hand[8])) / palm_width
            pressure = _clamp((1.25 - pinch_ratio) / 1.05, 0.15, 1.0)
        except (IndexError, AttributeError, TypeError):
            pressure = 0.45

        if velocity >= self.movement_threshold:
            self._last_motion_time = now
        recent_motion = self._last_motion_time is not None and now - self._last_motion_time <= 0.10
        normalized_speed = _clamp((self._speed - self.movement_threshold) / 0.90, 0.0, 1.0)
        active = recent_motion and confidence >= 0.45
        acceleration = (self._speed - self._previous_speed) / dt
        self._last_time = now
        self._last_position = position
        return BowMovement(
            active=active,
            direction=self._direction if active else 0,
            speed=normalized_speed if active else 0.0,
            velocity=self._speed,
            acceleration=acceleration,
            pressure_proxy=pressure,
            confidence=confidence,
        )
