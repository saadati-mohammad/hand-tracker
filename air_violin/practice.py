"""Exercises operate on inferred musical control, not measured sound or technique."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev

from .instrument import note_name


@dataclass(frozen=True)
class Exercise:
    title: str
    help: str
    notes: tuple[int, ...] = ()
    lanes: tuple[int, ...] = ()
    mode: str = "pitch"

    def guide(self, index):
        if index >= len(self.notes):
            return "Exercise complete. Restart to try again."
        note = note_name(self.notes[index])
        hints = ""
        if self.lanes:
            strings = {0: "lowest", 1: "second-lowest", 2: "second-highest", 3: "highest"}
            hints = f" · {strings[self.lanes[index]]} string"
        return f"Target {index + 1}/{len(self.notes)}: {note}{hints}"


def exercises(tuning):
    g, d, a, e = (round(v) for v in tuning)
    return (
        Exercise("Free play", "Explore the instrument without targets."),
        Exercise("Open strings", "Lift every finger. Hold each open string for about a quarter second.",
                 (g, d, a, e), (0, 1, 2, 3), "open"),
        Exercise("G major", "Match each pitch. Move the fingertip toward the bridge to raise pitch.",
                 (55, 57, 59, 60, 62, 64, 66, 67)),
        Exercise("A natural minor", "Play an ascending natural minor scale.", (57, 59, 60, 62, 64, 65, 67, 69)),
        Exercise("Chromatic", "Play consecutive semitones. Avoid jumping past a target.", tuple(range(55, 68))),
        Exercise("Intonation", "Hold each target within ±15 cents; the readout uses synthesized pitch.",
                 (57, 60, 64, 71), mode="intonation"),
        Exercise("Vibrato", "Rock one curved finger along the neck while sustaining its pitch.",
                 (d + 2, a + 2), mode="vibrato"),
        Exercise("Bow control", "Use an even stroke; the target speed is 0.55–1.65 shoulder widths per second.",
                 (d, a), (1, 2), "bow"),
        Exercise("String crossing", "Move between the calibrated bow lanes. Keep your fingers lifted.",
                 (g, d, g, a, e, a, d), (0, 1, 0, 2, 3, 2, 1), "open"),
    )


class Practice:
    def __init__(self, exercise):
        self.exercise = exercise
        self.index, self.held = 0, 0.0

    def update(self, performance, dt):
        e = self.exercise
        if self.index >= len(e.notes):
            return
        target = e.notes[self.index]
        tolerance = 0.15 if e.mode == "intonation" else (0.43 if e.mode == "vibrato" else 0.26)
        valid = any(abs(v.pitch - target) <= tolerance and (not e.lanes or e.lanes[self.index] == v.string)
                    and (e.mode != "open" or v.finger == -1) for v in performance.voices)
        valid &= e.mode != "vibrato" or performance.vibrato
        valid &= e.mode != "bow" or 0.55 <= performance.speed <= 1.65
        self.held = self.held + min(dt, 0.1) if valid else 0.0
        if self.held >= (0.40 if e.mode == "intonation" else 0.24):
            self.index += 1
            self.held = 0.0


class Session:
    def __init__(self, started, record=False):
        self.started = started
        self.active_seconds = 0.
        self.last = ()
        self.notes = 0
        self.cents_sum = 0.
        self.cents_sq = 0.
        self.speed_sum = 0.
        self.speed_sq = 0.
        self.vibrato = 0.
        self.strings = Counter()
        self.samples = [] if record else None
        self.previous = None
        self.last_capture = -1.0

    def update(self, p, now):
        elapsed = max(0., now - self.started)
        dt = min(0.1, max(0., now - self.previous)) if self.previous is not None else 0.
        self.previous = now
        identities = tuple((v.string, round(v.pitch)) for v in p.voices)
        self.notes += sum(note not in self.last for note in identities)
        self.last = identities
        if p.voices:
            cents = mean(100 * (v.pitch - round(v.pitch)) for v in p.voices)
            self.active_seconds += dt
            self.cents_sum += dt * abs(cents)
            self.cents_sq += dt * cents ** 2
            self.speed_sum += dt * p.speed
            self.speed_sq += dt * p.speed ** 2
            self.vibrato += dt * p.vibrato
            for v in p.voices:
                self.strings[v.string] += dt
        if self.samples is not None and len(self.samples) < 36000 and elapsed - self.last_capture >= 0.018:
            self.samples.append({"t": round(elapsed, 4), "voices": [[v.string, round(v.pitch, 5),
                                 round(v.level, 4), round(v.pressure, 4)] for v in p.voices]})
            self.last_capture = elapsed

    def summary(self, now, practice):
        d = self.active_seconds
        return {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "exercise": practice.exercise.title, "duration_s": round(max(0, now - self.started), 1),
                "active_s": round(d, 1), "note_onsets": self.notes,
                "mean_abs_cents": round(self.cents_sum / d, 1) if d else None,
                "pitch_rms_cents": round((self.cents_sq / d) ** .5, 1) if d else None,
                "bow_speed_sd": round(max(0., self.speed_sq / d - (self.speed_sum / d) ** 2) ** .5, 2) if d else None,
                "vibrato_s": round(self.vibrato, 1), "string_seconds": [round(self.strings[i], 1) for i in range(4)],
                "targets_hit": practice.index, "targets_total": len(practice.exercise.notes)}


def import_notes(path):
    """Flatten monophonic MIDI or plain MusicXML to pitch targets, not a score renderer."""
    path = Path(path)
    if path.stat().st_size > 2_000_000:
        raise ValueError("Choose a score smaller than 2 MB.")
    if path.suffix.lower() in (".mid", ".midi"):
        import mido

        score = mido.MidiFile(path)
        notes = [m.note for m in score if m.type == "note_on" and m.velocity and m.channel != 9]
    elif path.suffix.lower() in (".xml", ".musicxml"):
        from defusedxml import ElementTree

        root = ElementTree.parse(path).getroot()
        if root.tag.rsplit("}", 1)[-1] != "score-partwise":
            raise ValueError("Use a score-partwise MusicXML file, not .mxl or score-timewise.")
        notes = []
        semitones = dict(zip("CDEFGAB", (0, 2, 4, 5, 7, 9, 11)))
        first_part = root.find("{*}part")
        if first_part is not None:
            for note in first_part.findall(".//{*}note"):
                pitch = note.find("{*}pitch")
                if pitch is not None and note.find("{*}chord") is None:
                    step = pitch.findtext("{*}step", "")
                    octave = int(pitch.findtext("{*}octave", "4"))
                    alter = int(pitch.findtext("{*}alter", "0"))
                    notes.append(12 * (octave + 1) + semitones[step] + alter)
    else:
        raise ValueError("Choose a MIDI or uncompressed MusicXML file.")
    notes = tuple(n for n in notes[:256] if 45 <= n <= 100)
    if not notes:
        raise ValueError("No playable pitches in the first 256 notes.")
    return Exercise("Imported score", "Practice pitch order only; timing, chords and rhythm are not scored.", notes)
