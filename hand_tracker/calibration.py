"""User-specific 2D calibration for the virtual fingerboard and bow axis.

The profile intentionally stores normalized image coordinates. It does not
claim to recover metric depth from a monocular RGB camera.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

Vec2 = tuple[float, float]


def _point(value) -> Vec2 | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    try:
        x, y = float(value[0]), float(value[1])
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(x) and math.isfinite(y) and -0.25 <= x <= 1.25 and -0.25 <= y <= 1.25):
        return None
    return (x, y)


def distance(a: Vec2, b: Vec2) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


@dataclass
class CalibrationProfile:
    """Four screen-space anchors captured in the user's playing posture."""

    instrument_nut: Vec2 | None = None
    instrument_bridge: Vec2 | None = None
    bow_start: Vec2 | None = None
    bow_end: Vec2 | None = None
    handedness: str = "right"
    updated_at: float | None = None

    @property
    def fingerboard_ready(self) -> bool:
        return (
            self.instrument_nut is not None
            and self.instrument_bridge is not None
            and distance(self.instrument_nut, self.instrument_bridge) >= 0.055
        )

    @property
    def bow_ready(self) -> bool:
        return (
            self.bow_start is not None
            and self.bow_end is not None
            and distance(self.bow_start, self.bow_end) >= 0.055
        )

    @property
    def complete(self) -> bool:
        return self.fingerboard_ready and self.bow_ready

    @property
    def quality(self) -> float:
        """A geometric calibration-quality estimate, not a tracking probability."""
        quality = 0.0
        if self.fingerboard_ready:
            length = distance(self.instrument_nut, self.instrument_bridge)
            quality += 0.55 * min(1.0, length / 0.24)
        if self.bow_ready:
            length = distance(self.bow_start, self.bow_end)
            quality += 0.45 * min(1.0, length / 0.24)
        return round(quality, 3)

    def capture(self, anchor: str, point: Iterable[float]) -> None:
        """Set an anchor after validating its normalized camera coordinates."""
        value = _point(tuple(point))
        if value is None:
            raise ValueError("The tracked point is outside the camera image.")
        fields = {
            "nut": "instrument_nut",
            "bridge": "instrument_bridge",
            "bow-start": "bow_start",
            "bow-end": "bow_end",
        }
        if anchor not in fields:
            raise ValueError(f"Unknown calibration anchor: {anchor}")
        field = fields[anchor]
        if anchor in ("bridge", "bow-end"):
            start_name = "instrument_nut" if anchor == "bridge" else "bow_start"
            start = getattr(self, start_name)
            if start is not None and distance(start, value) < 0.055:
                raise ValueError("Move farther from the first calibration point and try again.")
        setattr(self, field, value)

    def clear(self) -> None:
        self.instrument_nut = None
        self.instrument_bridge = None
        self.bow_start = None
        self.bow_end = None
        self.updated_at = None

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "instrument_nut": list(self.instrument_nut) if self.instrument_nut else None,
            "instrument_bridge": list(self.instrument_bridge) if self.instrument_bridge else None,
            "bow_start": list(self.bow_start) if self.bow_start else None,
            "bow_end": list(self.bow_end) if self.bow_end else None,
            "handedness": self.handedness,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, value: dict | None) -> "CalibrationProfile":
        if not isinstance(value, dict):
            return cls()
        handedness = value.get("handedness", "right")
        if handedness not in ("right", "left"):
            handedness = "right"
        updated_at = value.get("updated_at")
        try:
            updated_at = float(updated_at) if updated_at is not None else None
        except (TypeError, ValueError):
            updated_at = None
        return cls(
            instrument_nut=_point(value.get("instrument_nut")),
            instrument_bridge=_point(value.get("instrument_bridge")),
            bow_start=_point(value.get("bow_start")),
            bow_end=_point(value.get("bow_end")),
            handedness=handedness,
            updated_at=updated_at,
        )


def virtual_fingerboard(profile: CalibrationProfile) -> tuple[Vec2, Vec2, bool]:
    """Return the calibrated nut/bridge axis, or a clearly uncalibrated fallback."""
    if profile.fingerboard_ready:
        return profile.instrument_nut, profile.instrument_bridge, True
    return (0.19, 0.57), (0.68, 0.57), False


def virtual_bow_axis(profile: CalibrationProfile) -> tuple[Vec2, Vec2, bool]:
    """Return a calibrated bow-travel axis or a horizontal 2D fallback."""
    if profile.bow_ready:
        return profile.bow_start, profile.bow_end, True
    return (0.22, 0.48), (0.78, 0.48), False
