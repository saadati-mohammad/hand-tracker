# Installation

Air Violin Studio is a desktop application. The simplest option on Windows is its standalone, single-file executable; source installation is available for Linux, macOS, and development. Camera and audio hardware/drivers remain necessary on every platform.

## Windows one-file app (no Python install)

Download [Air Violin Studio.exe from the latest release](https://github.com/saadati-mohammad/hand-tracker/releases/latest/download/Air%20Violin%20Studio.exe), save it, and double-click it. It includes the Python runtime, application dependencies, and MediaPipe models. No terminal, `pip`, separate model download, or multi-step installer is needed. The app uses one main window; click its **X** or press **Q** to close it cleanly.

The executable is 64-bit Windows and is not code-signed yet. Windows SmartScreen can show a first-run warning; only download it from the official repository release page. Allow camera access in Windows privacy settings and connect speakers/headphones. The executable cannot supply physical camera/audio devices or operating-system permissions.

## Python environment

From the repository root:

```bash
python3 -m venv .venv
```

Activate it and install the project:

```bash
# Linux / macOS
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

The package requires Python 3.10+. Its declared Python dependencies include `opencv-contrib-python`, `mediapipe`, `numpy`, and `sounddevice`. Use a desktop OpenCV build, not `opencv-python-headless`, to show the application window.

## Native dependencies

The Python wheels do not guarantee that every operating system has camera, graphics, or audio system libraries installed.

- On Debian/Ubuntu, common missing runtime libraries can be installed with `sudo apt install libgl1 libegl1 libportaudio2`. Names differ across distributions and releases.
- On macOS, install PortAudio with the system package manager if `sounddevice` cannot load it, then grant camera/microphone-related permissions as applicable (the app does not capture microphone audio).
- On Windows, allow camera access for desktop applications and verify that the selected audio output is enabled.

No native package command was executed in the build sandbox; verify package names for the target distribution.

## Launch and camera selection

```bash
python -m hand_tracker --list-cameras
python -m hand_tracker
```

Choose a camera explicitly if needed:

```bash
python -m hand_tracker --camera 1
```

Other launch options:

```bash
python -m hand_tracker --handedness left
python -m hand_tracker --no-mirror
python -m hand_tracker --width 1280 --height 720
```

The `air-violin` console command is installed by the package and has the same default behavior. Start with `--help` to see supported flags.

## First run

The studio opens the camera locally and displays a welcome screen. Press **Enter** to play immediately or **C** to calibrate. On the calibration screen, use **N**, **B**, **1**, and **2** to capture the four 2D anchors, then **S** to save. In settings, **A** tests/retries audio and **D** cycles output devices.

User preferences are saved under the platform config directory. Set `AIR_VIOLIN_HOME` to use another local directory. See [calibration](calibration.md) and [troubleshooting](troubleshooting.md).
