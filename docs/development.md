# Development

## Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The app itself needs the GUI-enabled OpenCV build, MediaPipe Tasks native runtime, and a desktop session. Offline tests use fakes and do not need camera/audio hardware, but they still import the declared Python dependencies.

## Checks

```bash
python -m unittest discover -s tests -v
ruff check hand_tracker tests docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
ruff format --check hand_tracker/audio.py hand_tracker/calibration.py hand_tracker/instrument.py hand_tracker/music.py hand_tracker/paths.py hand_tracker/practice.py hand_tracker/settings.py hand_tracker/storage.py hand_tracker/studio.py hand_tracker/studio_render.py hand_tracker/tracking.py tests/test_audio.py tests/test_instrument.py tests/test_paths.py tests/test_studio.py docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
python -m compileall -q hand_tracker tests docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
```

Tests use synthetic MediaPipe-style landmark objects and offline audio rendering. `tests/test_studio.py` also drives the application loop with fake capture/tracker objects. Do not describe those tests as physical hardware verification.

## Build the distributable wheel

```bash
python -m pip wheel --no-deps . --wheel-dir dist
```

The wheel contains the package and the existing MediaPipe `.task` model/data files under `share/air-violin-studio/assets`. `hand_tracker.paths` looks for assets in the source tree, PyInstaller bundle, and installation data path. For a development install, the source tree is used directly.

## Build the standalone Windows app

On a Windows x64 host, install the developer extra and run:

```powershell
python -m pip install -e ".[dev]"
python tools/build_standalone.py
```

PyInstaller creates a windowed one-file executable under `dist/` and runs `--bundle-smoke-test` against the packaged models and imports. It does not need a camera, audio output, or open desktop window for that smoke test. PyInstaller builds native binaries for the current OS; it does not cross-compile Windows executables from Linux/macOS. The GitHub Actions workflow builds Windows x64 artifacts on pull requests/master updates and attaches the executable to a published release.

To regenerate the README screenshots, run `python docs/render_ui_previews.py`. It exercises the real renderer with labeled synthetic frames and metrics; it does not claim live camera or audio behavior.

## Design constraints

- Keep camera/model inference out of the audio callback.
- Do not queue stale camera frames; preserve a latest-snapshot handoff.
- Keep audio control immutable across the thread boundary.
- Keep all normal camera processing local.
- Never label 2D inferred bend/contact/pressure as physical force or depth.
- New audio behavior must have deterministic offline coverage and a graceful device-unavailable path.
- Recording/export must remain explicit; do not add automatic camera recording.

## Repository notes

The original generic tracker remains behind `python -m hand_tracker --legacy`. Its tests are retained. The repository has no `LICENSE` file, so contributors should not add licensing claims without project-owner direction. Bundled model assets are existing third-party artifacts; check upstream terms before repackaging them.
