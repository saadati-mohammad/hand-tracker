"""Locate model assets in an installed wheel, checkout or application bundle."""

import sys
import sysconfig
from pathlib import Path


def asset_dirs() -> tuple[Path, ...]:
    bundled = getattr(sys, "_MEIPASS", None)
    suffix = Path("share/air-violin-studio/assets")
    user_scheme = sysconfig.get_preferred_scheme("user")
    user_data = Path(sysconfig.get_path("data", scheme=user_scheme))
    return (*((Path(bundled) / "assets",) if bundled else ()),
            Path(__file__).resolve().parent.parent / "assets",
            Path(sys.prefix) / suffix, Path(sysconfig.get_path("data")) / suffix,
            user_data / suffix)


def asset_dir() -> Path:
    return next((p for p in asset_dirs() if p.is_dir()), asset_dirs()[0])


def asset(name: str) -> Path:
    for directory in asset_dirs():
        path = directory / name
        if path.is_file():
            return path
    raise FileNotFoundError(f"Missing asset '{name}'. Reinstall Air Violin Studio or restore assets/.")
