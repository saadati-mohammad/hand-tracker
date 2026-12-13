"""Build and smoke-test a self-contained, single-file desktop executable.

Run with ``python tools/build_standalone.py`` after installing the project and
its development extra. PyInstaller outputs an OS-specific binary under ``dist``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ENTRY = ROOT / "packaging" / "launcher.py"
DIST = ROOT / "dist"
WORK = ROOT / "build" / "pyinstaller"
APP_NAME = "Air Violin Studio"


def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        raise SystemExit(
            'PyInstaller is missing. Install the dev extra with: python -m pip install -e ".[dev]"'
        )

    for required in (
        "face_landmarker.task",
        "hand_landmarker.task",
        "pose_landmarker_lite.task",
        "face_mesh_connections.json",
    ):
        if not (ASSETS / required).is_file():
            raise SystemExit(f"Required bundled asset was not found: {ASSETS / required}")

    WORK.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_NAME,
        "--paths",
        str(ROOT),
        "--specpath",
        str(WORK),
        "--distpath",
        str(DIST),
        "--workpath",
        str(WORK),
        "--collect-all",
        "mediapipe",
        "--collect-all",
        "cv2",
        "--collect-all",
        "sounddevice",
        "--add-data",
        f"{ASSETS}{os.pathsep}assets",
    ]
    icon = ASSETS / "air_violin.ico"
    if sys.platform == "win32" and icon.is_file():
        command.extend(("--icon", str(icon)))
    command.append(str(ENTRY))

    print("Building the single-file GUI application for", sys.platform)
    subprocess.run(command, cwd=ROOT, check=True)

    executable = DIST / (f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME)
    if not executable.is_file():
        raise SystemExit(f"PyInstaller completed but no executable was created at {executable}")

    print("Smoke-testing the bundled modules and model assets (no camera or audio device required)...")
    smoke = subprocess.run(
        [str(executable), "--bundle-smoke-test"],
        cwd=ROOT,
        timeout=240,
        check=False,
    )
    if smoke.returncode:
        raise SystemExit(f"The packaged-app smoke test failed with exit code {smoke.returncode}")

    digest_builder = hashlib.sha256()
    with executable.open("rb") as binary:
        for block in iter(lambda: binary.read(1024 * 1024), b""):
            digest_builder.update(block)
    digest = digest_builder.hexdigest()
    print(f"Ready: {executable.relative_to(ROOT)} ({executable.stat().st_size:,} bytes)")
    print(f"SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
