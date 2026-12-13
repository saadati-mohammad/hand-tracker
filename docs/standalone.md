# Standalone desktop build

## What users receive

The Windows release is one 64-bit `.exe`. It bundles the Python runtime, application modules, MediaPipe/OpenCV/NumPy/sounddevice package files, and the four model/data assets. It is built with PyInstaller's **one-file, windowed** mode: users do not need Python, `pip`, a terminal window, or a separate model directory. The app still needs a real webcam, an available audio output device, and Windows camera permission.

The app has one main HighGUI window. Closing its native **X** button follows the same cleanup path as **Q**: session data is saved where possible, the audio stream is stopped, the camera worker and MediaPipe tracker are closed, and the window is destroyed. Startup errors in the frozen Windows build are shown in a native error dialog instead of disappearing into a hidden console.

`%APPDATA%/Air Violin Studio` stores settings, calibration, and recent summaries. Explicit camera recordings/landmark exports go to its `recordings` subdirectory by default. No recording starts automatically.

## Build locally

A native executable must be built on the target operating system; PyInstaller does not cross-compile Windows executables from Linux/macOS. On a Windows x64 development machine:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python tools/build_standalone.py
```

The result is `dist/Air Violin Studio.exe`. The builder includes the model assets, collects package resources and native libraries, sets `console=False`, and runs the packaged smoke test. The smoke test checks that the bundled models and Python/native modules can be imported without opening the camera, audio stream, or desktop UI. The executable is platform-specific and can be large because the ML runtime and models are embedded in the single file.

The `Build Windows standalone` GitHub Actions workflow performs the same build on a Windows runner for pull requests, master updates, manual runs, and published releases. Pull-request/master builds are downloadable as an Actions artifact; published releases attach the `.exe` directly as a release asset.

## Limitations and troubleshooting

- The release targets x64 Windows. Linux/macOS users should follow [installation](installation.md); a Windows `.exe` will not run on those systems.
- The executable is unsigned. Windows SmartScreen may show a reputation warning. Verify the download came from the repository's official Releases page.
- Model, Python, and Python-package files are bundled, but camera drivers, audio hardware, OS privacy permissions, and system services cannot be bundled.
- If SmartScreen or antivirus quarantines the file, obtain a fresh copy only from the official repository and follow your organization's security policy. Do not bypass a warning for a file from an unknown source.
- If a bundled model is genuinely missing/corrupt, the app shows an error dialog. Re-download the release rather than installing packages manually.

See [troubleshooting](troubleshooting.md) for camera, model-runtime, and audio-device guidance.
