"""Runtime settings for the legacy tracker and Air Violin Studio."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import cv2

from .storage import read_json, user_data_dir, write_json

TOGGLEABLE = (
    ("show_pose", "Pose skeleton"),
    ("show_hands", "Hand landmarks"),
    ("show_face", "Face mesh"),
    ("show_angles", "Joint angles"),
    ("show_posture", "Posture checks"),
    ("show_gestures", "Gesture labels"),
    ("show_speed", "Hand speed"),
    ("record_video", "Record video"),
    ("export_data", "Export landmark data"),
)


@dataclass
class Settings:
    """Settings retained by the original OpenCV full-body tracking utility."""

    show_pose: bool = True
    show_hands: bool = True
    show_face: bool = True
    show_angles: bool = True
    show_posture: bool = True
    show_gestures: bool = True
    show_speed: bool = True
    record_video: bool = False
    export_data: bool = False
    mirror: bool = True
    width: int | None = None
    height: int | None = None
    camera_index: int | None = None


@dataclass
class StudioSettings:
    """Persisted, user-facing settings for Air Violin Studio."""

    camera_index: int | None = None
    mirror: bool = True
    handedness: str = "right"
    width: int = 1280
    height: int = 720
    master_volume: float = 0.68
    reverb: float = 0.20
    master_tuning_cents: float = 0.0
    tuning: tuple[int, int, int, int] = (55, 62, 69, 76)
    audio_device: int | None = None
    audio_sample_rate: int = 48000
    audio_blocksize: int = 256
    tracking_sensitivity: float = 0.58
    show_landmarks: bool = False

    def __post_init__(self):
        self.handedness = "left" if self.handedness == "left" else "right"
        self.master_volume = _clamp(self.master_volume, 0.0, 1.0)
        self.reverb = _clamp(self.reverb, 0.0, 0.8)
        self.master_tuning_cents = _clamp(self.master_tuning_cents, -100.0, 100.0)
        self.tracking_sensitivity = _clamp(self.tracking_sensitivity, 0.0, 1.0)
        self.audio_sample_rate = _choice(self.audio_sample_rate, (44100, 48000, 96000), 48000)
        self.audio_blocksize = _choice(self.audio_blocksize, (128, 256, 512, 1024), 256)
        try:
            tuning = tuple(int(note) for note in self.tuning)
            if len(tuning) != 4 or any(note < 35 or note > 90 for note in tuning):
                raise ValueError
            if any(a >= b for a, b in zip(tuning, tuning[1:])):
                raise ValueError
            self.tuning = tuning
        except (TypeError, ValueError, OverflowError):
            self.tuning = (55, 62, 69, 76)
        self.width = max(320, min(int(self.width), 3840))
        self.height = max(240, min(int(self.height), 2160))
        if self.camera_index is not None:
            self.camera_index = max(0, int(self.camera_index))
        if self.audio_device is not None:
            self.audio_device = max(0, int(self.audio_device))

    @classmethod
    def load(cls, path=None) -> "StudioSettings":
        target = path or user_data_dir() / "settings.json"
        raw = read_json(target, {})
        if not isinstance(raw, dict):
            raw = {}
        allowed = {field for field in cls.__dataclass_fields__}
        values = {key: value for key, value in raw.items() if key in allowed}
        try:
            return cls(**values)
        except (TypeError, ValueError, OverflowError):
            return cls()

    def save(self, path=None):
        target = path or user_data_dir() / "settings.json"
        return write_json(target, asdict(self))


def _choice(value, choices, default):
    try:
        value = int(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return value if value in choices else default


def _clamp(value, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return low
    if not (value == value and abs(value) != float("inf")):
        return low
    return max(low, min(high, value))


class Menu:
    """A keyboard-driven settings overlay used by the legacy tracker."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.open = False
        self.selected = 0

    def move(self, delta: int):
        self.selected = (self.selected + delta) % len(TOGGLEABLE)

    def toggle(self) -> str:
        attr, _label = TOGGLEABLE[self.selected]
        setattr(self.settings, attr, not getattr(self.settings, attr))
        return attr

    def render(self, frame):
        """Draw the menu panel. Returns the frame (modified in place)."""
        h, w = frame.shape[:2]
        panel_w, row_h = 380, 34
        panel_h = row_h * (len(TOGGLEABLE) + 2) + 20
        x0, y0 = (w - panel_w) // 2, (h - panel_h) // 2

        overlay = frame.copy()
        cv2.rectangle(overlay, (x0, y0), (x0 + panel_w, y0 + panel_h), (25, 25, 25), -1)
        cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
        cv2.rectangle(frame, (x0, y0), (x0 + panel_w, y0 + panel_h), (0, 200, 255), 2)
        cv2.putText(
            frame,
            "Settings  (up/down, enter, esc)",
            (x0 + 16, y0 + 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 200, 255),
            1,
        )

        for i, (attr, label) in enumerate(TOGGLEABLE):
            y = y0 + 44 + i * row_h
            enabled = getattr(self.settings, attr)
            if i == self.selected:
                cv2.rectangle(frame, (x0 + 6, y - 20), (x0 + panel_w - 6, y + 10), (60, 60, 60), -1)
                color = (255, 255, 255)
            else:
                color = (170, 170, 170)
            cv2.putText(frame, label, (x0 + 20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)
            state = "ON" if enabled else "OFF"
            state_color = (0, 220, 0) if enabled else (90, 90, 220)
            cv2.putText(frame, state, (x0 + panel_w - 80, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, state_color, 2)

        footer = f"camera {self.settings.camera_index}   mirror {self.settings.mirror}"
        cv2.putText(
            frame, footer, (x0 + 16, y0 + panel_h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1
        )
        return frame
