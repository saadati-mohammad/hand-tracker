"""Validated local settings and opt-in session persistence."""

from dataclasses import asdict, dataclass, fields
import json
from math import isfinite
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .calibration import Calibration
from .instrument import OPEN


def data_dir() -> Path:
    if override := os.environ.get("AIR_VIOLIN_HOME"):
        return Path(override).expanduser()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "Air Violin Studio"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "air-violin-studio"


@dataclass(frozen=True)
class Settings:
    camera: int = 0
    mirror: bool = True
    left_handed: bool = False
    device: int = -1
    sample_rate: int = 0
    block_size: int = 256
    low_latency: bool = True
    backend: str = "Built-in"
    soundfont: str = ""
    a4: float = 440.0
    tuning: tuple[float, ...] = OPEN
    volume: float = 0.7
    reverb: float = 0.12
    stereo: bool = True
    sensitivity: float = 1.0
    correction: float = 0.25
    double_stops: bool = False
    reduced_motion: bool = False
    show_camera: bool = True
    language: str = "English"

    @classmethod
    def clean(cls, raw):
        base = cls()
        result = {}
        limits = {"camera": (0, 15), "device": (-1, 4096), "a4": (415, 466), "volume": (0, 1),
                  "reverb": (0, 0.45), "sensitivity": (0.5, 2), "correction": (0, 1)}
        choices = {"block_size": (0, 128, 256, 512, 1024), "sample_rate": (0, 44100, 48000, 96000),
                   "backend": ("Built-in", "SoundFont"), "language": ("English", "فارسی")}
        for field in fields(cls):
            name = field.name
            default = getattr(base, name)
            value = raw.get(name, default)
            if name in limits and type(value) is type(default) and limits[name][0] <= value <= limits[name][1]:
                result[name] = value
            elif name in choices and type(value) is type(default) and value in choices[name]:
                result[name] = value
            elif type(default) is bool and type(value) is bool:
                result[name] = value
            elif name == "soundfont" and isinstance(value, str) and len(value) < 4096:
                result[name] = value
            elif name == "tuning" and isinstance(value, (list, tuple)) and len(value) == 4:
                if all(type(note) in (int, float) and isfinite(note) and 45 <= note <= 88 for note in value):
                    result[name] = tuple(float(note) for note in value)
        return cls(**result)


def read(path, default):
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return default


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            tmp = Path(file.name)
            json.dump(payload, file, ensure_ascii=False, allow_nan=False, indent=2)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class Store:
    def __init__(self, root=None):
        self.root = data_dir() if root is None else Path(root)

    def load(self):
        data = read(self.root / "settings.json", {})
        data = data if isinstance(data, dict) else {}
        payload = data.get("settings", {})
        settings = Settings.clean(payload if isinstance(payload, dict) else {})
        try:
            calibration = Calibration.from_json(data["calibration"])
        except (ValueError, TypeError, KeyError, OverflowError, IndexError):
            calibration = None
        return settings, calibration

    def save(self, settings, calibration):
        write(self.root / "settings.json", {"settings": asdict(settings),
                                            "calibration": calibration.to_json() if calibration else None})

    def history(self):
        data = read(self.root / "history.json", [])
        return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []

    def append(self, summary):
        write(self.root / "history.json", [summary, *self.history()[:49]])
