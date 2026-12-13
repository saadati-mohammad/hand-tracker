"""Stateful musical interpretation of the calibrated motion, independent of I/O."""

from dataclasses import dataclass
from math import exp, log2

from .calibration import Calibration
from .tracking import Observation, clamp

OPEN = (55.0, 62.0, 69.0, 76.0)
STRINGS = ("G", "D", "A", "E")
NAMES = ("C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B")
FRESH_SECONDS = 0.16


def note_name(pitch: float) -> str:
    note = round(pitch)
    return f"{NAMES[note % 12]}{note // 12 - 1}"


def frequency(pitch: float, a4: float = 440.0) -> float:
    return a4 * 2 ** ((pitch - 69.0) / 12.0)


def semitones(fraction: float) -> float:
    return -12.0 * log2(1.0 - clamp(fraction, 0.0, 0.75))


def smooth(previous: float, current: float, dt: float, tau: float) -> float:
    return previous + (current - previous) * (1 - exp(-dt / tau))


@dataclass(frozen=True)
class Voice:
    string: int
    pitch: float
    level: float
    pressure: float = 0.45
    finger: int = -1
    fraction: float = 0.0


@dataclass(frozen=True)
class Performance:
    voices: tuple[Voice, ...] = ()
    speed: float = 0.0
    direction: int = 0
    lane: float = 0.0
    stroke: float = 0.0
    dynamic: float = 0.0
    confidence: float = 0.0
    articulation: str = "Rest"
    vibrato: bool = False


SILENCE = Performance()


class Instrument:
    def __init__(self, calibration: Calibration, tuning=OPEN, sensitivity=1.0,
                 correction=0.25, double_stops=False):
        self.c = calibration
        self.tuning = tuning
        self.sensitivity = sensitivity
        self.correction = correction
        self.double_stops = double_stops
        self.reset()

    def reset(self):
        self.last = None
        self.speed = self.lane = self.stroke = 0.0
        self.direction = 0
        self.string = None
        self.last_bow = -10.0
        self.onset = -10.0
        self.last_release = -10.0
        self.last_active = False
        self.pitches = {}
        self.fingers = {}
        self.double_frames = 0
        self.pivot = None
        self.trend = 0
        self.last_turn = -10.0
        self.vibrato_until = -10.0
        self.turn_count = 0

    def _pitch(self, observation, string, dt):
        c = self.c
        candidates = []
        for i, finger in enumerate(observation.fingers):
            relative = finger.tip - c.board_point(0, string)
            fraction = relative.dot(c.board_axis) / c.length
            distance = abs(relative.dot(c.board_axis.cross_axis))
            held = self.fingers.get(string) == i
            # Side-on 2D views have no pressure. Require a curled tip near the board.
            if (-0.035 < fraction < 0.78 and finger.curl > (0.16 if held else 0.23)
                    and distance < c.finger_width * (0.45 if held else 0.37)):
                candidates.append((fraction, i))
        fraction, finger = max(candidates, default=(0.0, -1))
        offset = semitones(fraction)
        uncorrected = self.tuning[string] + offset
        # Allow slides; attraction tends to zero at the half-semitone boundary.
        note_offset = offset - round(offset)
        target = uncorrected - self.correction * (1 - 2 * abs(note_offset)) * note_offset
        old = self.pitches.get(string, target)
        tau = 0.012 + 0.018 * clamp(abs(old - target) / 5)
        pitch = smooth(old, target, dt, tau)
        self.pitches[string] = pitch
        self.fingers[string] = finger
        return pitch, finger, clamp(fraction, 0, 0.75), uncorrected

    def _vibrato(self, now, voice, raw):
        identity = (voice.string, round(raw), voice.finger)
        if self.pivot is None or identity != self.pivot[0] or voice.finger < 0:
            self.pivot = identity, raw
            self.trend, self.turn_count = 0, 0
            self.last_turn = self.vibrato_until = -10.0
            return False
        last = self.pivot[1]
        diff = raw - last
        if abs(diff) >= 0.045:
            new_trend = 1 if diff > 0 else -1
            if self.trend and new_trend != self.trend:
                interval = now - self.last_turn
                self.turn_count = self.turn_count + 1 if 0.045 <= interval <= 0.20 else 0
                self.last_turn = now
                if self.turn_count >= 2:
                    self.vibrato_until = now + 0.25
            self.trend = new_trend
            self.pivot = identity, raw
        return now <= self.vibrato_until

    def update(self, o: Observation | None, now: float) -> Performance:
        if o is None or o.confidence < 0.52:
            self.reset()
            return SILENCE
        c = self.c
        raw = o.bow - c.bow_origin
        stroke, lane = raw.dot(c.bow_axis), raw.dot(c.cross_axis)
        previous = self.last
        if previous is None or not 0 < now - previous[0] <= FRESH_SECONDS:
            self.reset()
            self.last = now, stroke
            self.lane, self.stroke = lane, stroke
            return Performance(confidence=o.confidence, lane=lane, stroke=stroke)
        dt = now - previous[0]
        self.last = now, stroke
        self.lane = smooth(self.lane, lane, dt, 0.026)
        self.stroke = smooth(self.stroke, stroke, dt, 0.018)
        inst = clamp((stroke - previous[1]) / dt, -11.0, 11.0)
        self.speed = smooth(self.speed, inst, dt, 0.025 if abs(inst) > 0.6 else 0.036)
        nearest = min(range(4), key=lambda i: abs(self.lane - c.lanes[i]))
        if self.string is None or (abs(self.lane - c.lanes[self.string])
                                   > abs(self.lane - c.lanes[nearest]) + c.lane_spacing * 0.23):
            self.string = nearest
        string = self.string
        span = c.lane_spacing * 0.76
        grip_margin = max(0.25, c.grip * 0.57)
        grip_fit = abs(o.grip - c.grip) / grip_margin
        elbow_offset = (o.bow - o.bow_elbow).norm
        contact = (abs(self.stroke) <= c.half_stroke * 1.28 and 0.08 <= elbow_offset <= 2.1
                   and c.lanes[0] - span <= self.lane <= c.lanes[-1] + span and grip_fit < 1)
        speed = abs(self.speed)
        threshold = (0.20 if not self.last_active else 0.12) / self.sensitivity
        moving = speed >= threshold and abs(inst) > threshold * 0.50
        direction = (1 if self.speed > 0 else -1) if moving else self.direction
        reversed_bow = self.direction != 0 and direction != self.direction
        self.direction = direction
        if moving and contact:
            self.last_bow = now
        active = contact and (moving or (self.last_active and now - self.last_bow < 0.068))
        level = clamp((speed - threshold * 0.48) * self.sensitivity / 3.1) ** 0.68
        if not moving:
            level = min(0.13, level)
        pressure = clamp(1.0 - o.grip / (max(0.15, c.grip) * 1.65), 0.10, 0.94)
        pitch0 = self.pitches.get(string)
        pitch, finger, fraction, raw_pitch = self._pitch(o, string, dt)
        articulation = "Rest"
        voices = ()
        vibrato = False
        if active:
            main = Voice(string, pitch, max(0.025, level), pressure, finger, fraction)
            voices = (main,)
            vibrato = self._vibrato(now, main, raw_pitch)
            if not self.last_active:
                self.onset = now
                articulation = "Staccato" if speed > 1.35 and now - self.last_release < 0.43 else "Attack"
            elif reversed_bow:
                articulation = "Détaché"
            elif pitch0 is not None and abs(pitch0 - pitch) > 0.05:
                articulation = "Legato"
            else:
                articulation = "Sustain"
            second = min((i for i in range(4) if abs(i - string) == 1),
                         key=lambda i: abs(self.lane - c.lanes[i]))
            midpoint = (c.lanes[second] + c.lanes[string]) / 2
            if (self.double_stops and o.confidence >= 0.75 and grip_fit < 0.65
                    and abs(self.lane - midpoint) < c.lane_spacing * 0.12):
                self.double_frames += 1
                if self.double_frames >= 3:
                    p2, f2, x2, _ = self._pitch(o, second, dt)
                    voices += (Voice(second, p2, level * 0.57, pressure, f2, x2),)
            else:
                self.double_frames = 0
        else:
            if self.last_active:
                self.last_release = now
            self.double_frames = 0
            self.pivot = None
        self.last_active = active
        return Performance(voices, speed, direction if active else 0, self.lane, self.stroke,
                           level if active else 0.0, o.confidence, articulation, vibrato)
