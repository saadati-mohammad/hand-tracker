"""Small, local-only persistence helpers for Air Violin Studio."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def user_data_dir() -> Path:
    """Return the per-user config directory, honoring XDG/APPDATA conventions."""
    override = os.environ.get("AIR_VIOLIN_HOME")
    if override:
        return Path(override).expanduser()

    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return root / "Air Violin Studio"
    if os.sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Air Violin Studio"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "air-violin-studio"


def read_json(path: str | Path, default: Any) -> Any:
    """Read JSON without turning a damaged preference file into a startup crash."""
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, PermissionError, IsADirectoryError, json.JSONDecodeError, OSError):
        return default


def write_json(path: str | Path, value: Any) -> Path:
    """Atomically write JSON so an interruption cannot truncate user settings."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return target
