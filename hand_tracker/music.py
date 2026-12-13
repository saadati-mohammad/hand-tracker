"""Musical state, audio-control mapping and honest session measurements."""

from __future__ import annotations

import time
from dataclasses import dataclass

from .audio import AudioControl
from .instrument import BowMovement, FingerNote, midi_name, midi_to_hz
from .settings import StudioSettings


@dataclass(frozen=True)
class PerformanceState:
    playing: bool = False
    note_label: str = "--"
    string_name: str = "--"
    finger: str = "--"
    midi: float | None = None
    frequency: float = 0.0
    bow_direction: int = 0
    bow_speed: float = 0.0
    pressure_proxy: float = 0.0
    vibrato_cents: float = 0.0
    tracking_quality: float = 0.0
    status: str = "Waiting for hands"
    secondary_note: str | None = None


class MusicController:
    """Translate hand-derived controls into a lock-free immutable audio snapshot."""

    def __init__(self, sensitivity: float = 0.58):
        self.sensitivity = max(0.0, min(1.0, float(sensitivity)))
        self.state = PerformanceState()
        self.started_at = time.monotonic()
        self.play_seconds = 0.0
        self.notes_played = 0
        self.bow_strokes = 0
        self.vibrato_frames = 0
        self.string_usage = {"G": 0, "D": 0, "A": 0, "E": 0}
        self._last_active = False
        self._last_note_key: tuple[str, str] | None = None
        self._last_update: float | None = None
        self._last_direction = 0
        self._pitch_error_total = 0.0
        self._pitch_samples = 0

    def update(
        self,
        finger: FingerNote | None,
        bow: BowMovement,
        now: float,
        settings: StudioSettings,
    ) -> tuple[PerformanceState, AudioControl]:
        dt = 0.0 if self._last_update is None else max(0.0, min(0.25, now - self._last_update))
        self._last_update = now
        minimum_quality = 0.58 - 0.28 * self.sensitivity
        tracking_quality = min(finger.confidence if finger else 0.0, bow.confidence)
        tracking_ready = bool(finger and finger.confidence >= minimum_quality)
        playing = bool(tracking_ready and bow.active and bow.speed > 0.0)

        if playing and finger is not None:
            note_key = (finger.note_name, finger.string_name)
            if not self._last_active or note_key != self._last_note_key:
                self.notes_played += 1
                self.string_usage[finger.string_name] += 1
            self.play_seconds += dt
            if finger.vibrato_cents >= 5.0:
                self.vibrato_frames += 1
            nearest = round(finger.midi)
            self._pitch_error_total += abs(finger.midi - nearest) * 100.0
            self._pitch_samples += 1
            if bow.direction and self._last_direction and bow.direction != self._last_direction:
                self.bow_strokes += 1
            if bow.direction:
                self._last_direction = bow.direction
        elif not bow.active:
            self._last_direction = 0

        self._last_active = playing
        self._last_note_key = (finger.note_name, finger.string_name) if finger else None

        if finger is None:
            status = "Show your fingering hand"
        elif not tracking_ready:
            status = "Move into view for a steady hand lock"
        elif not bow.active:
            status = "Move the bow hand to sound a note"
        elif playing:
            status = "Bowing - sound active"
        else:
            status = "Tracking"

        tuning_offset = settings.master_tuning_cents / 100.0
        tuned_midi = finger.midi + tuning_offset if finger else None
        frequency = midi_to_hz(tuned_midi) if tuned_midi is not None else 440.0
        secondary_midi = (
            finger.secondary_midi + tuning_offset
            if finger is not None and finger.secondary_midi is not None
            else None
        )
        secondary_frequency = midi_to_hz(secondary_midi) if secondary_midi is not None and playing else 0.0
        state = PerformanceState(
            playing=playing,
            note_label=midi_name(tuned_midi) if tuned_midi is not None else "--",
            string_name=finger.string_name if finger else "--",
            finger=finger.finger if finger else "--",
            midi=finger.midi if finger else None,
            frequency=frequency,
            bow_direction=bow.direction if bow.active else 0,
            bow_speed=bow.speed if bow.active else 0.0,
            pressure_proxy=bow.pressure_proxy if bow.active else 0.0,
            vibrato_cents=finger.vibrato_cents if finger else 0.0,
            tracking_quality=tracking_quality,
            status=status,
            secondary_note=(midi_name(secondary_midi) if secondary_midi is not None and playing else None),
        )
        audio = AudioControl(
            frequency=frequency,
            secondary_frequency=secondary_frequency,
            active=playing,
            bow_speed=bow.speed if playing else 0.0,
            pressure_proxy=bow.pressure_proxy,
            vibrato_cents=finger.vibrato_cents if playing and finger else 0.0,
            vibrato_rate=finger.vibrato_rate if playing and finger else 5.0,
            volume=settings.master_volume,
            reverb=settings.reverb,
        )
        self.state = state
        return state, audio

    @property
    def pitch_stability_cents(self) -> float | None:
        if not self._pitch_samples:
            return None
        return self._pitch_error_total / self._pitch_samples

    def summary(self) -> dict:
        elapsed = max(0.0, time.monotonic() - self.started_at)
        return {
            "duration_seconds": round(elapsed, 1),
            "bowed_seconds": round(self.play_seconds, 1),
            "played_notes": self.notes_played,
            "bow_direction_changes": self.bow_strokes,
            "pitch_deviation_mean_cents": (
                round(self.pitch_stability_cents, 1) if self.pitch_stability_cents is not None else None
            ),
            "vibrato_samples": self.vibrato_frames,
            "strings_used": {key: value for key, value in self.string_usage.items()},
        }
