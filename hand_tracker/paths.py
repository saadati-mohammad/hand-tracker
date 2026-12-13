"""Locate model assets whether running from source or a PyInstaller bundle."""

import sys
import sysconfig
from pathlib import Path


def asset_dir() -> Path:
    """Locate model assets in a source checkout, wheel install or PyInstaller app."""
    bundled = getattr(sys, "_MEIPASS", None)
    candidates = []
    if bundled:
        candidates.append(Path(bundled) / "assets")
    candidates.extend(
        (
            Path(__file__).resolve().parent.parent / "assets",
            Path(sys.prefix) / "assets",
            Path(sys.prefix) / "share" / "air-violin-studio" / "assets",
            Path(sysconfig.get_path("data")) / "share" / "air-violin-studio" / "assets",
        )
    )
    try:
        candidates.append(
            Path(sysconfig.get_path("data", scheme="posix_user")) / "share" / "air-violin-studio" / "assets"
        )
    except (KeyError, ValueError):
        pass
    for directory in candidates:
        if directory.is_dir() and any(directory.glob("*.task")):
            return directory
    return candidates[0] if candidates else Path(__file__).resolve().parent.parent / "assets"


def asset(name: str) -> Path:
    path = asset_dir() / name
    if not path.exists():
        raise FileNotFoundError(f"Missing asset '{name}'. Expected it in {asset_dir()}.")
    return path
