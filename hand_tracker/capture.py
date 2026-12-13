"""Camera discovery and capture."""

from __future__ import annotations

import os
import sys

import cv2

DEFAULT_BACKEND = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
CANDIDATE_INDICES = (0, 1, 2, 3, 4)


class CameraError(RuntimeError):
    pass


def _probe(index: int, backend: int) -> cv2.VideoCapture | None:
    cap = cv2.VideoCapture(index, backend)
    keep = False
    try:
        if cap.isOpened():
            ok, image = cap.read()
            if ok and image is not None and image.size:
                keep = True
                return cap
    finally:
        if not keep:
            cap.release()
    return None


def open_camera(index: int | None = None, backend: int = DEFAULT_BACKEND):
    """Open a camera that actually delivers frames; keep the legacy overrides."""
    if index is None:
        env = os.environ.get("HAND_TRACKER_CAMERA")
        if env:
            try:
                index = int(env)
            except ValueError as exc:
                raise CameraError("HAND_TRACKER_CAMERA must be a camera index.") from exc
    if index is None and len(sys.argv) > 1 and sys.argv[1].isdigit():
        index = int(sys.argv[1])
    candidates = (index,) if index is not None else CANDIDATE_INDICES
    backends = (backend, cv2.CAP_ANY) if backend == cv2.CAP_DSHOW else (backend,)
    for candidate in candidates:
        for item in backends:
            try:
                cap = _probe(candidate, item)
            except cv2.error:
                continue
            if cap is not None:
                return cap
    raise CameraError(f"No working camera found (tried {list(candidates)}). Check permissions and camera index.")


def list_cameras(max_index: int = 6) -> list[int]:
    found = []
    for index in range(max_index):
        try:
            cap = open_camera(index)
        except CameraError:
            continue
        found.append(index)
        cap.release()
    return found


def configure(cap, width: int | None = None, height: int | None = None):
    if width:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    if height:
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return actual_resolution(cap)


def actual_resolution(cap) -> tuple[int, int]:
    return (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
