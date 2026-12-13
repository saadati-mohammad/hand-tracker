"""Deterministic practice targets, simple accuracy feedback and metronome timing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Exercise:
    key: str
    title: str
    description: str
    midi_notes: tuple[int, ...]
    loop: bool = True


EXERCISES = (
    Exercise("free", "Free play", "Play without targets.", ()),
    Exercise("open", "Open strings", "G3 - D4 - A4 - E5", (55, 62, 69, 76)),
    Exercise("g-major", "G major", "One-octave scale", (55, 57, 59, 60, 62, 64, 66, 67, 69)),
    Exercise("d-major", "D major", "One-octave scale", (62, 64, 66, 67, 69, 71, 73, 74, 76)),
    Exercise("a-minor", "A natural minor", "One-octave scale", (57, 59, 60, 62, 64, 65, 67, 69)),
    Exercise("chromatic", "Chromatic", "Semitone movement", tuple(range(55, 68))),
)


class PracticeSession:
    """Tracks target-note progress; timing uses monotonic time supplied by caller."""

    def __init__(self, bpm: int = 72):
        self.bpm = max(40, min(180, int(bpm)))
        self.exercise = EXERCISES[0]
        self.open_string_notes = (55, 62, 69, 76)
        self.target_index = 0
        self.hits = 0
        self.attempts = 0
        self.best_cents_error: float | None = None
        self.metronome = False
        self._next_beat: float | None = None
        self._last_observed_midi: float | None = None

    @property
    def target_midi(self) -> int | None:
        if not self.exercise.midi_notes:
            return None
        return self.exercise.midi_notes[self.target_index % len(self.exercise.midi_notes)]

    @property
    def target_label(self) -> str:
        if self.target_midi is None:
            return "FREE PLAY"
        return midi_name(self.target_midi)

    @property
    def accuracy(self) -> float | None:
        return self.hits / self.attempts if self.attempts else None

    def set_open_strings(self, midi_notes) -> None:
        if len(midi_notes) == 4:
            self.open_string_notes = tuple(int(note) for note in midi_notes)
            if self.exercise.key == "open":
                self.exercise = Exercise("open", "Open strings", "Configured tuning", self.open_string_notes)
                self.target_index = 0

    def select(self, key_or_index: str | int) -> Exercise:
        if isinstance(key_or_index, int):
            index = max(0, min(len(EXERCISES) - 1, key_or_index))
            selected = EXERCISES[index]
        else:
            selected = next((item for item in EXERCISES if item.key == key_or_index), EXERCISES[0])
        if selected.key == "open":
            self.exercise = Exercise("open", "Open strings", "Configured tuning", self.open_string_notes)
        else:
            self.exercise = selected
        self.target_index = 0
        self._last_observed_midi = None
        self.hits = 0
        self.attempts = 0
        self.best_cents_error = None
        return self.exercise

    def adjust_tempo(self, delta: int) -> int:
        self.bpm = max(40, min(180, self.bpm + int(delta)))
        self._next_beat = None
        return self.bpm

    def observe(self, midi: float | None, active: bool, now: float) -> bool | None:
        """Score each new active pitch once; return hit/miss or None for no event."""
        if not active or midi is None:
            self._last_observed_midi = None
            return None
        if self._last_observed_midi is not None and abs(midi - self._last_observed_midi) < 0.42:
            return None
        self._last_observed_midi = midi
        target = self.target_midi
        if target is None:
            return None
        error = abs(midi - target) * 100.0
        self.attempts += 1
        self.best_cents_error = error if self.best_cents_error is None else min(self.best_cents_error, error)
        hit = error <= 55.0
        if hit:
            self.hits += 1
            self.target_index = (self.target_index + 1) % len(self.exercise.midi_notes)
        return hit

    def poll_metronome(self, now: float) -> bool:
        """Return True once per beat when enabled; safe if the UI stalls briefly."""
        if not self.metronome:
            self._next_beat = None
            return False
        interval = 60.0 / self.bpm
        if self._next_beat is None:
            self._next_beat = now
        if now + 0.005 < self._next_beat:
            return False
        self._next_beat = now + interval
        return True


def midi_name(midi: float) -> str:
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    note = int(round(midi))
    return f"{names[note % 12]}{note // 12 - 1}"
