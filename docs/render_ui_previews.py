"""Render clearly labeled, synthetic UI previews for README documentation.

Run from the repository root with:
    python docs/render_ui_previews.py

These images exercise the real StudioRenderer, but the landmarks, camera frame,
and session figures are synthetic. They are not evidence of live camera/audio use.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def make_demo_frame() -> np.ndarray:
    """Draw a non-photographic stick-figure camera panel as obvious demo data."""
    height, width = 720, 1280
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.array((39, 47, 61), dtype=np.float32)[None, None, :]
    bottom = np.array((15, 19, 28), dtype=np.float32)[None, None, :]
    frame = np.broadcast_to(top * (1.0 - y) + bottom * y, (height, width, 3)).astype(np.uint8).copy()

    joints = {
        "head": (650, 125),
        "left_shoulder": (535, 255),
        "right_shoulder": (770, 255),
        "left_elbow": (410, 330),
        "right_elbow": (965, 325),
        "left_wrist": (475, 250),
        "right_wrist": (1040, 270),
        "spine": (650, 520),
    }
    teal = (137, 207, 186)
    gold = (118, 213, 255)
    cv2.circle(frame, joints["head"], 56, (87, 101, 119), 3, cv2.LINE_AA)
    for start, end in (
        ("left_shoulder", "right_shoulder"),
        ("left_shoulder", "spine"),
        ("right_shoulder", "spine"),
        ("left_shoulder", "left_elbow"),
        ("left_elbow", "left_wrist"),
        ("right_shoulder", "right_elbow"),
        ("right_elbow", "right_wrist"),
    ):
        cv2.line(frame, joints[start], joints[end], teal, 7, cv2.LINE_AA)
    for name in ("left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist"):
        cv2.circle(frame, joints[name], 12, gold if "wrist" in name else teal, -1, cv2.LINE_AA)

    for wrist, direction in ((joints["left_wrist"], -1), (joints["right_wrist"], 1)):
        for finger in range(4):
            start = (wrist[0] + direction * (finger - 1) * 10, wrist[1] + 4)
            end = (start[0] + direction * (finger - 1) * 9, start[1] - 32 - finger * 2)
            cv2.line(frame, start, end, (208, 216, 226), 3, cv2.LINE_AA)
            cv2.circle(frame, end, 4, gold, -1, cv2.LINE_AA)
    cv2.rectangle(frame, (24, height - 64), (480, height - 25), (24, 28, 39), -1)
    cv2.putText(
        frame,
        "SYNTHETIC DEMO INPUT - NOT A LIVE CAMERA",
        (39, height - 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (118, 213, 255),
        1,
        cv2.LINE_AA,
    )
    return frame


def fake_hand():
    hand = [SimpleNamespace(x=0.48, y=0.45, z=0.0) for _ in range(21)]
    for index, x in ((5, 0.44), (9, 0.47), (13, 0.50), (17, 0.53)):
        hand[index] = SimpleNamespace(x=x, y=0.44, z=0.0)
    hand[8] = SimpleNamespace(x=0.49, y=0.40, z=0.0)
    return hand


def main() -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from hand_tracker.calibration import CalibrationProfile
    from hand_tracker.music import PerformanceState
    from hand_tracker.practice import PracticeSession
    from hand_tracker.settings import StudioSettings
    from hand_tracker.studio_render import StudioRenderer

    output = ROOT / "docs" / "images"
    output.mkdir(parents=True, exist_ok=True)
    renderer = StudioRenderer()
    profile = CalibrationProfile(
        instrument_nut=(0.29, 0.50),
        instrument_bridge=(0.65, 0.47),
        bow_start=(0.44, 0.42),
        bow_end=(0.79, 0.40),
    )
    settings = StudioSettings(audio_device=None, tracking_sensitivity=0.62)
    state = PerformanceState(
        playing=True,
        note_label="A4",
        string_name="A",
        finger="index",
        midi=69.12,
        frequency=443.1,
        bow_direction=1,
        bow_speed=0.72,
        pressure_proxy=0.58,
        vibrato_cents=18.0,
        tracking_quality=0.91,
        status="Bowing - output device unavailable",
    )
    frame = make_demo_frame()
    common = {
        "camera_frame": frame,
        "state": state,
        "profile": profile,
        "settings": settings,
        "fps": 27.4,
        "audio_ready": False,
        "audio_error": "Preview only - no hardware output connected",
        "instrument_hand": fake_hand(),
        "body_visible": True,
        "hands_count": 2,
        "preview_mode": True,
    }

    calibration_common = {
        **common,
        "state": PerformanceState(status="Waiting for calibration input"),
        "profile": CalibrationProfile(instrument_nut=profile.instrument_nut, bow_start=profile.bow_start),
        "calibration_message": "Preview only - capture real anchors with your webcam.",
    }
    screens = {
        "welcome": renderer.render("home", profile=profile, settings=settings, preview_mode=True),
        "live": renderer.render("live", **common),
        "calibration": renderer.render("calibration", **calibration_common),
    }
    practice = PracticeSession()
    practice.select("g-major")
    practice.hits = 5
    practice.attempts = 7
    screens["practice"] = renderer.render("practice", practice=practice, **common)
    screens["settings"] = renderer.render(
        "settings",
        settings=settings,
        audio_error="Preview only - no hardware output connected",
        preview_mode=True,
    )
    screens["session-summary"] = renderer.render(
        "summary",
        session_summary={
            "duration_seconds": 182.4,
            "bowed_seconds": 96.8,
            "played_notes": 74,
            "bow_direction_changes": 21,
            "pitch_deviation_mean_cents": 18.6,
            "vibrato_samples": 132,
            "strings_used": {"G": 8, "D": 19, "A": 28, "E": 19},
            "practice_hits": 5,
            "practice_attempts": 7,
            "practice_accuracy": 5 / 7,
        },
        preview_mode=True,
    )

    for name, image in screens.items():
        destination = output / f"{name}.png"
        if not cv2.imwrite(str(destination), image):
            raise OSError(f"Could not write preview image: {destination}")
        print(destination.relative_to(ROOT))


if __name__ == "__main__":
    main()
