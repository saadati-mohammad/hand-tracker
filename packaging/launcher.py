"""PyInstaller entry point for the one-file, no-console desktop application."""

from __future__ import annotations

import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _prepare_windowed_stdio() -> None:
    """Avoid print() crashes in PyInstaller's GUI build, which has no console."""
    if not getattr(sys, "frozen", False):
        return
    for stream_name in ("stdin", "stdout", "stderr"):
        if getattr(sys, stream_name, None) is None:
            setattr(sys, stream_name, open(os.devnull, "w", encoding="utf-8"))


def _bundle_smoke_test() -> None:
    """Verify bundled Python modules and model assets without camera/display hardware."""
    import cv2
    import mediapipe
    import numpy
    import sounddevice

    from hand_tracker.paths import asset

    required = (
        "face_landmarker.task",
        "hand_landmarker.task",
        "pose_landmarker_lite.task",
        "face_mesh_connections.json",
    )
    missing = [name for name in required if not asset(name).is_file()]
    if missing:
        raise SystemExit(f"Bundled asset(s) missing: {', '.join(missing)}")
    # Keep references alive through import so the smoke test exercises all native modules.
    _ = cv2, mediapipe, numpy, sounddevice


def main() -> int:
    _prepare_windowed_stdio()
    if "--bundle-smoke-test" in sys.argv:
        _bundle_smoke_test()
        return 0

    from hand_tracker.__main__ import main as app_main

    return app_main()


if __name__ == "__main__":
    raise SystemExit(main())
