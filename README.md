# Air Violin Studio

**Play a virtual violin with a webcam.** Air Violin Studio maps two-hand movement to a four-string fingerboard and a bow-driven, procedural bowed-string sound. Vision stays local; recording and landmark export are opt-in.

> This is an expressive 2D webcam instrument, not a physical violin simulator. An RGB camera cannot measure string pressure, bow friction, touch, or true depth. Fingering and bow contact are inferred movement proxies and should be calibrated for each camera and player.

## At a glance

- **Input:** ordinary RGB webcam; no violin, bow, gloves, or motion-capture system required.
- **Instrument:** left hand fingers the virtual fingerboard; right hand bows it (roles switch for left-handed players).
- **Sound:** generated locally by a polyphonic, harmonic bowed-string model. No SoundFont or third-party samples are bundled.
- **Interface:** desktop OpenCV window with welcome, live performance, calibration, practice, settings, and session-summary screens.
- **Network:** no network connection is used during normal play.
- **Standalone launch:** a Windows x64 one-file `.exe` bundles Python, the vision/audio dependencies, and all model assets. Double-click it; no Python or pip installation is required. A webcam and audio output are still physical hardware requirements.
- **Source platform scope:** Python 3.10+ with a desktop display, a webcam, and local audio output. Camera, graphics, permissions, and device drivers remain operating-system dependent.

## Visual showcase

These screenshots are rendered by the application's real `StudioRenderer`. The preview badge and stick-figure camera panel identify simulated data; session numbers are illustrative, not a real player session. No webcam/audio hardware was connected for these captures.

| Welcome | Live performance (simulated input) |
| --- | --- |
| ![Air Violin Studio welcome screen](docs/images/welcome.png) | ![Air Violin Studio live screen with labeled synthetic input](docs/images/live.png) |

| Calibration (simulated anchors) | Practice (illustrative target state) |
| --- | --- |
| ![Calibration screen preview with simulated anchors](docs/images/calibration.png) | ![Practice studio preview with illustrative progress](docs/images/practice.png) |

| Settings (preview only) | Session summary (illustrative figures) |
| --- | --- |
| ![Settings screen preview](docs/images/settings.png) | ![Session summary preview with illustrative values](docs/images/session-summary.png) |

Regenerate with `python docs/render_ui_previews.py`; the script labels all content as a synthetic UI preview.

## What works in this release

| Area | Implemented behavior |
| --- | --- |
| Webcam vision | MediaPipe hand and pose landmarks; physical left/right hand roles are resolved for mirrored and unmirrored input. |
| Fingerboard | Four string lanes, a per-user nut-to-bridge 2D axis, open strings, four finger-tip candidates, continuous pitch from stopped-string length, higher positions, string crossings, and configurable open-string tuning. |
| Bow | Calibrated wrist travel, direction changes, speed-dependent dynamics, a grip/pinch expression proxy, and release after motion stops or tracking is lost. Pose wrist landmarks can help estimate arm motion when the hand is briefly occluded. |
| Sound | Continuous bowed-string synthesis, smooth attack/release, pitch glide, detected vibrato, optional high-confidence double stops, stereo output, room-like delay, and practice metronome clicks. |
| Practice | Free play, open strings, G-major, D-major, A-natural-minor, and chromatic targets; configurable tempo, metronome, and estimated pitch-match feedback. |
| Desktop UI | Camera preview, virtual fingerboard overlay, violin illustration, note/string feedback, bow direction and dynamics, four-anchor calibration screen, settings, and session summary. |
| Local data | Settings, calibration anchors, and a small recent-session history are stored locally. Video and landmark export start only after the user presses a recording/export key. |
| Compatibility | The original generic hand/body tracker remains available with `--legacy`. |

## Contents

- [Visual showcase](#visual-showcase)
- [Browser experience](#browser-experience)
- [Install](#install)
- [One-file Windows app](#one-file-windows-app)
- [Quick start](#quick-start)
- [First calibration](#first-calibration)
- [How to play](#how-to-play)
- [Practice studio](#practice-studio)
- [Controls](#controls)
- [Audio model and tuning](#audio-model-and-tuning)
- [Architecture](#architecture)
- [Privacy and local files](#privacy-and-local-files)
- [Tests and development](#tests-and-development)
- [Known limitations](#known-limitations)
- [Contributing](#contributing)
- [Roadmap](#roadmap)
- [Credits and licensing](#credits-and-licensing)

## Browser experience

The repository also contains an install-free browser experience in `web/`. It uses the camera and Web Audio directly in the browser, keeps vision processing on-device, and offers camera play, touch play, calibration, practice, settings, and local session history. The Python desktop application and its v2.1.0 release remain separate and unchanged by the browser runtime.

```bash
npm ci
npm run dev
```

Camera access requires HTTPS (or localhost) and a browser that supports camera capture, workers, WASM, and Web Audio. Touch play works without camera permission. See [the browser architecture and migration notes](docs/browser-product.md) for the ported math, desktop-only features, and unmeasured hardware limits.

## One-file Windows app

**To just run the program, download [Air Violin Studio for Windows](https://github.com/saadati-mohammad/hand-tracker/releases/latest/download/Air.Violin.Studio.exe) and double-click the single `.exe`.** It opens the studio directly, without a terminal/console window or separate model/dependency installs. The native window's **X** button or **Q** cleanly closes the app and releases the camera/audio resources.

The standalone build targets **64-bit Windows** and bundles Python, the Python packages, and all MediaPipe model assets. It still requires a working webcam, local audio output, and permission to use the camera. The executable is currently unsigned, so Windows SmartScreen may show a first-run warning; download it only from this repository's official Releases page. For Linux/macOS, use the source installation below.

## Install

### Requirements for source installation

- Python 3.10 or newer.
- A desktop session that supports OpenCV HighGUI.
- A webcam supported by OpenCV.
- A local output device and a working PortAudio backend for sound.
- The bundled MediaPipe Tasks models (already in this repository and package).

On Linux, OpenCV/MediaPipe may need system graphics libraries (including GL/EGL), and `sounddevice` needs PortAudio. For Debian/Ubuntu, the common runtime packages are:

```bash
sudo apt install libgl1 libegl1 libportaudio2
```

Package names vary by distribution. On macOS, install PortAudio with the system package manager if the audio backend cannot load. Windows and macOS camera/audio permissions may need to be enabled in system privacy settings.

### Source install

```bash
git clone https://github.com/saadati-mohammad/hand-tracker.git
cd hand-tracker
python3 -m venv .venv
```

Activate the environment, then install the project:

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

The project installs the full `opencv-contrib-python` build, MediaPipe, NumPy, and `sounddevice`. A headless OpenCV wheel is not suitable for the desktop window. No model download is needed after installation.

To install developer tools as well:

```bash
python -m pip install -e ".[dev]"
```

## Quick start

Check camera indices, then launch the studio:

```bash
python -m hand_tracker --list-cameras
python -m hand_tracker
```

The installed console command is equivalent:

```bash
air-violin
```

Choose a specific camera or handedness when launching:

```bash
python -m hand_tracker --camera 1
python -m hand_tracker --handedness left
python -m hand_tracker --no-mirror
```

`--width` and `--height` request a camera resolution; the camera driver may choose another. Settings are remembered locally. The first launch opens the camera preview and welcome screen; press **Enter** for free play, or **C** to calibrate first.

To run the original hand/pose/face tracking tool instead:

```bash
python -m hand_tracker --legacy
```

## First calibration

1. Put the camera at about eye level, far enough away to keep your upper body and both hands in frame. Use even front lighting and avoid a bright window behind you.
2. From the welcome or live screen, press **C**. The preview is mirrored by default so movement feels natural.
3. Hold the fingerboard hand in your intended playing posture. Move its **index fingertip** to the on-screen position you want to use as the virtual nut and press **N**.
4. Move that fingertip along the virtual neck to the bridge end and press **B**. These two points define the personalized 2D pitch axis.
5. Move the bow wrist through a comfortable stroke. Press **1** at one end and **2** at the other. Those anchors define bow travel and direction.
6. Press **S** to save. Calibration is stored on this device. Press **A** for an A4 audio test, or **R** to clear the anchors and start again.
7. If you switch camera, mirror mode, or handedness, recalibrate. The no-calibration fallback is horizontal and approximate.

For a left-handed setup, open **S**ettings and press **H**. The instrument/fingerboard hand becomes the physical right hand and the bow hand becomes the physical left hand; changing sides clears the old anchors.

More detail: [Calibration guide](docs/calibration.md).

## How to play

- **Fingerboard hand:** move its fingertips in the calibrated virtual neck region. A clearly bent fingertip near a string lane is treated as a stopped note; when no finger contact proxy is confident, the palm position selects an open string. Pitch follows the fingertip projection continuously along the calibrated nut-to-bridge axis.
- **String selection:** move across the four calibrated lanes (G, D, A, E in standard tuning). The active lane is highlighted in the camera preview and virtual instrument.
- **Bow hand:** move the wrist back and forth along the calibrated bow axis. A stationary hand releases the sound; bow speed controls amplitude and spectral brightness. Reversing direction changes bow direction without restarting the oscillator phase.
- **Expression:** repeated small pitch reversals can add vibrato. Finger movement is continuous, so slides and portamento-like transitions are available. A thumb-index spacing estimate changes a *pressure proxy*; it is not measured force.
- **Double stops:** two-string output is attempted only when two distinct finger/string contacts clear strict confidence gates. Treat it as experimental; monocular geometry can confuse adjacent fingers.

A stable, unobstructed view usually matters more than high resolution. If the note jumps between lanes, recalibrate and reduce movement perpendicular to the virtual fingerboard. If the bow does not engage, recalibrate its travel axis and make a longer, clearer stroke.

## Practice studio

Press **P** from the welcome/live screen. The practice screen remains playable; it does not lock the instrument or require a lesson sequence.

| Key | Exercise |
| --- | --- |
| `0` | Free play |
| `1` | Open strings (uses the selected tuning) |
| `2` | G major, one octave |
| `3` | D major, one octave |
| `4` | A natural minor, one octave |
| `5` | Chromatic semitone exercise |
| `+` / `-` | Increase/decrease tempo |
| `M` | Toggle metronome |
| `L` | Return to live performance |

Practice feedback compares the mapped virtual pitch to the next target. It is not microphone-based pitch detection and cannot validate physical intonation. The metronome and exercise progress are local to the active session.

## Controls

### Welcome / live

| Key | Action |
| --- | --- |
| `Enter` | Start free play / return to live performance |
| `P` | Practice studio |
| `C` | Calibration |
| `S` | Settings |
| `Space` | Mute/unmute the instrument |
| `+` / `-` | Adjust master volume |
| `R` | Start/stop an explicitly initiated camera-video recording |
| `E` | Start/stop an explicitly initiated landmark CSV/JSON export |
| `V` | Open session summary |
| `Esc` | Return to welcome from another screen; quit from welcome |
| `Q` | Quit from any screen |
| Native window **X** | Close the application and release devices |

### Calibration

| Key | Action |
| --- | --- |
| `N` / `B` | Capture nut / bridge from the instrument-hand index fingertip |
| `1` / `2` | Capture bow start / bow end from the bow wrist |
| `S` | Save calibration locally |
| `A` | Play a short A4 audio test (or retry audio output) |
| `R` | Clear calibration anchors |

### Settings

| Key | Action |
| --- | --- |
| `H` | Toggle right-/left-handed setup; recalibration required |
| `M` | Toggle mirrored preview; recalibration required |
| `C` | Cycle cameras that currently deliver frames |
| `D` | Cycle available audio output devices |
| `U` | Cycle standard, whole-step-down, and E-flat open-string presets |
| `T` / `Y` | Raise/lower master tuning by 5 cents (clamped to ±100 cents) |
| `+` / `-` | Master volume |
| `[` / `]` | Reverb amount |
| `L` | Toggle fingertip landmark overlay |
| `,` / `.` | Lower/raise tracking sensitivity |
| `B` | Cycle audio buffer size (128, 256, 512, 1024 frames) |
| `F` | Cycle audio sample rate (44.1, 48, 96 kHz) |
| `A` | Audio test or retry output |

## Audio model and tuning

Air Violin Studio synthesizes sound in-process rather than playing a beep or loading a bundled sample library. The current model combines a bank of phase-continuous harmonics, bow-speed/pressure-proxy-dependent spectral tilt, a smooth amplitude envelope, pitch glide, vibrato modulation, restrained stereo delay, and a short metronome click. The generated voice is deliberately deterministic and requires no copyrighted audio assets.

The timbre is **procedural and violin-inspired**, not a commercial multi-sampled violin. It may sound synthetic, especially on small speakers. `sounddevice`/PortAudio owns the output stream; camera inference and the UI do not run in the audio callback. If PortAudio is missing or the output device fails, the UI reports that sound is unavailable and provides a retry/device-selection path. Offline synthesis remains testable without speakers.

Settings **D** cycles output devices, **A** tests/retries audio, **B** cycles 128/256/512/1024-frame buffers, and **F** cycles 44.1/48/96 kHz sample rates. Smaller buffers may reduce audio buffering on supported devices, but can also cause dropouts. End-to-end response depends on camera inference, scheduling, device drivers, and display refresh; the isolated DSP benchmark below is not end-to-end latency.

Standard violin open strings are G3, D4, A4, E5 (MIDI 55, 62, 69, 76). The pitch map uses the ideal stopped-string relationship `f / f0 = L / (L - x)` over the calibrated 2D length coordinate. The `U` presets include standard tuning, all strings down a tone, and an E-flat top string; master tuning shifts all strings.

Details and implementation tradeoffs: [Audio engine](docs/audio-engine.md).

## Architecture

```mermaid
flowchart LR
    CAM[RGB webcam] --> CAP[TrackingWorker - camera thread]
    CAP --> MP[MediaPipe pose + hands]
    MP --> MAP[2D calibration + hand roles]
    MAP --> FB[FingerboardInterpreter]
    MAP --> BOW[BowMotionTracker]
    FB --> MUSIC[MusicController]
    BOW --> MUSIC
    MUSIC --> SNAP[Immutable audio control snapshot]
    SNAP --> SYN[BowedStringSynth - PortAudio callback]
    SYN --> OUT[Speakers / headphones]
    MP --> STATE[Latest tracking snapshot]
    STATE --> UI[OpenCV desktop renderer]
    MUSIC --> UI
    CAL[Local calibration/settings] <--> MAP
    CAL <--> UI
```

The vision worker publishes only its newest frame; it does not build a backlog of stale images. Music control runs on the UI thread for each new tracking result, then passes an immutable snapshot to the audio callback. The renderer displays the same estimated state. Details: [Architecture](docs/architecture.md).

### Project layout

```text
hand_tracker/
  __main__.py       CLI, camera listing, legacy entry point
  studio.py         Studio UI loop, feature integration, local persistence
  tracking.py       Background capture/inference worker
  models.py         MediaPipe Tasks pose/hand/face lifecycle
  calibration.py    Normalized 2D instrument/bow anchors
  instrument.py     Fingerboard pitch map, hand roles, bow motion, vibrato estimate
  music.py          Musical state, session metrics, audio-control mapping
  audio.py          Procedural synth and optional PortAudio stream
  practice.py       Exercises, note targets, tempo and metronome timing
  studio_render.py  Welcome/live/practice/settings/summary screens
  storage.py        Atomic local JSON preferences/session storage
  capture.py        Camera probing and setup
  recorder.py       Explicit video and landmark export
  app.py            Original generic tracker (available with --legacy)
  paths.py          Source, installation and bundle asset lookup
packaging/
  launcher.py       GUI-safe PyInstaller entry point and packaged smoke test
tools/
  build_standalone.py Build, bundle and smoke-test a one-file native executable
tests/
  test_audio.py      Offline synthesis and release behavior
  test_instrument.py Calibration, pitch, handedness, bow and vibrato logic
  test_studio.py     Practice, persistence, renderer and fake-device integration
docs/
  installation.md    Python setup, native libraries, and launch options
  architecture.md    Data flow and threading boundaries
  calibration.md     Step-by-step 2D calibration and limits
  audio-engine.md    Signal model and device behavior
  user-guide.md      Playing, practice and controls
  troubleshooting.md Common camera, tracking and audio issues
  development.md    Tests, packaging and local development
  render_ui_previews.py  Recreate clearly labeled synthetic UI previews
  images/           Screenshot previews with simulated state labels
```

## Session summary and measurements

Press **V** during a performance to see session duration, bowed time, note changes, bow-direction changes, vibrato-sample count, practice hit rate, string usage, and estimated distance from the nearest semitone. The pitch estimate comes from the calibrated 2D hand/fingerboard map, not a microphone or physical string measurement.

## Privacy and local files

- MediaPipe inference runs locally. The application does not send camera frames, landmarks, calibration, or practice data to a server.
- Camera preview is active while the studio is open, but **recording is off by default**.
- `R` explicitly starts/stops camera-video recording; `E` explicitly starts/stops landmark CSV/JSON export. Source runs save to `recordings/` by default; the standalone Windows app uses `%APPDATA%/Air Violin Studio/recordings`. `--outdir DIR` can override it. The application does not record microphone/audio output.
- Settings, calibration, and recent-session summaries are saved under the platform's user config directory (`$XDG_CONFIG_HOME/air-violin-studio` on Linux, `~/Library/Application Support/Air Violin Studio` on macOS, `%APPDATA%/Air Violin Studio` on Windows). Set `AIR_VIOLIN_HOME` to override it.
- Use `Q` to quit; active audio voices are released and camera/model resources are closed.

## Tests and development

With the project dependencies installed:

```bash
python -m unittest discover -s tests -v
ruff check hand_tracker tests docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
ruff format --check hand_tracker/audio.py hand_tracker/calibration.py hand_tracker/instrument.py hand_tracker/music.py hand_tracker/paths.py hand_tracker/practice.py hand_tracker/settings.py hand_tracker/storage.py hand_tracker/studio.py hand_tracker/studio_render.py hand_tracker/tracking.py tests/test_audio.py tests/test_instrument.py tests/test_paths.py tests/test_studio.py docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
python -m compileall -q hand_tracker tests docs/render_ui_previews.py packaging/launcher.py tools/build_standalone.py
```

The tests use synthetic landmarks, a fake camera/tracker, offline DSP, and headless rendering. They do not require a webcam, PortAudio device, or GUI window. Physical camera/audio validation was not possible in the build environment; see [known limitations](#known-limitations).

To package a wheel:

```bash
python -m pip wheel --no-deps . --wheel-dir dist
```

The `.task` models and face-connection map are installed under `share/air-violin-studio/assets` and resolved by the application for a local install. The supported interactive installation uses the GUI-enabled `opencv-contrib-python` wheel. Automated tests do not create GUI windows or require a camera, but this project's declared runtime dependency remains the full OpenCV package.

## Known limitations

- A single RGB camera gives normalized 2D landmarks, not metric depth, touch, force, friction, or true string contact. Camera angle, lighting, hand occlusion, and calibration errors affect notes.
- The procedural timbre is expressive and polyphonic but is not a high-end recorded violin sample library. No actual speakers/audio device were available in the build sandbox.
- The 2D contact heuristic may misclassify curled fingers; double stops are conservative and experimental. The app does not yet provide a full multi-stage lighting/pose wizard, score reader, MIDI/MusicXML import, drone accompaniment, session replay, or dedicated vibrato/bow technique curricula. The desktop UI is keyboard-driven OpenCV HighGUI; mouse controls, screen-reader support, localization, and a rendering-quality setting are not implemented.
- No physical webcam, desktop GUI, or sound output was available for hardware verification in this environment. Camera/model startup also requires platform GL/EGL libraries; a missing native library is reported rather than silently bypassed.
- The repository does not currently contain a `LICENSE` file. Check with the project owner before redistribution; no license is implied by this README.

## Contributing

Contributions are welcome. Before opening a change, read [Development](docs/development.md), preserve the explicit-recording and local-first privacy defaults, add deterministic tests for behavior, and document any UI/keyboard changes. Run the full test, Ruff, formatting, compilation, and wheel-build checks. There is no `CONTRIBUTING.md` or repository license yet; do not assume a license for redistribution.

## Roadmap

The following are future opportunities, not implemented features or promises: a guided camera/lighting/posture wizard; improved perspective and temporal filtering; dedicated bow-articulation, vibrato, and string-crossing curricula; a more realistic licensed sample-based timbre; score/MIDI/MusicXML support; drone accompaniment; and session replay. The current two-hand 2D mapping, practice targets, procedural synthesis, and local summary are the shipped scope described above.

## Credits and licensing

Computer vision uses MediaPipe Tasks and OpenCV; numerical synthesis uses NumPy and `sounddevice`/PortAudio for optional hardware output. Their upstream projects retain their own licenses. Air Violin Studio ships no third-party music recordings or SoundFonts. The bundled `.task` files are existing MediaPipe model assets in this repository; review their upstream attribution and terms before redistributing a modified bundle. There is no repository-level license declaration yet.

## More documentation

- [Installation](docs/installation.md)
- [User guide](docs/user-guide.md)
- [Calibration](docs/calibration.md)
- [Audio engine](docs/audio-engine.md)
- [Architecture](docs/architecture.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Development](docs/development.md)
- [Standalone packaging](docs/standalone.md)

**Make a gesture. Shape a note. Draw a bow through open air.**
