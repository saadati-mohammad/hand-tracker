# Architecture

Air Violin Studio keeps camera processing, musical interpretation, synthesis, and drawing in separate modules. The primary application reuses the repository's MediaPipe Tasks hand/pose tracking foundation and the existing recorder/camera helpers.

## Data flow

```mermaid
flowchart LR
    CAM[Webcam] --> TW[TrackingWorker]
    TW --> CAP[Frame capture + optional mirror]
    CAP --> MP[MediaPipe Tasks: pose + two hands]
    MP --> SNAP[Latest TrackingSnapshot]
    SNAP --> ROLES[Resolve physical hand roles]
    ROLES --> FB[FingerboardInterpreter]
    ROLES --> BOW[BowMotionTracker + pose wrist]
    FB --> MC[MusicController]
    BOW --> MC
    MC --> AC[Immutable AudioControl]
    AC --> SYN[BowedStringSynth]
    SYN --> PA[PortAudio / sounddevice]
    SNAP --> UI[StudioRenderer + OpenCV HighGUI]
    MC --> UI
    CAL[CalibrationProfile + StudioSettings JSON] <--> ROLES
    CAL <--> UI
```

## Thread boundaries

- **UI/main thread:** polls keyboard input, consumes the newest snapshot, updates musical state, draws the window, and handles local persistence.
- **Vision worker:** reads the camera, mirrors if configured, invokes MediaPipe, then publishes one current snapshot under a lock. It does not queue old frames; a slow model drops intermediate frames instead of creating visible latency.
- **Audio callback:** reads an immutable audio-control object and renders the next block. It does not wait on the vision worker or update GUI state. Offline synthesis tests call the same renderer without a device.

The Python/NumPy callback is not a hard-real-time audio engine. It is isolated and benchmarked offline, but operating-system scheduling and audio drivers still determine real latency and glitch behavior.

## Important modules

| Module | Responsibility |
| --- | --- |
| `capture.py` | Probe working camera indices and request dimensions. |
| `models.py` | Create/close MediaPipe pose and hand Tasks; optional face landmarker remains for legacy mode. |
| `tracking.py` | Background capture/inference loop and bounded latest-snapshot handoff. |
| `calibration.py` | Persist normalized 2D nut/bridge and bow-axis anchors; provide clearly marked fallbacks. |
| `instrument.py` | Resolve mirrored hand labels, infer finger/string contact, map stopped-string length to continuous pitch, estimate vibrato, derive bow direction/speed. |
| `music.py` | Gate notes, create display state and audio-control snapshots, accumulate session estimates. |
| `audio.py` | Procedural harmonic bowed-string synthesis, smooth release, delay, metronome and PortAudio lifecycle. |
| `practice.py` | Exercise definitions, target advancement, practice timing and metronome schedule. |
| `studio.py` | Integrate screen navigation, tracking state, audio, settings, recording, and session persistence. |
| `studio_render.py` | Draw the welcome, live, calibration, practice, settings, and summary screens from current state. |
| `storage.py` | Atomic local JSON writes and platform-specific configuration directory. |
| `recorder.py` | Explicit camera video and landmark CSV/JSON export. |

## Coordinate and sound contracts

Hand landmarks use normalized image coordinates. The calibration profile defines a 2D fingerboard axis; pitch is based on ideal stopped-string length. `FingerNote` carries continuous MIDI/frequency, string lane, candidate finger, confidence, and optional vibrato/double-stop estimates. `BowMovement` carries movement direction, normalized speed, confidence, acceleration, and a pressure proxy. Neither structure encodes measured force or metric depth.

`MusicController` combines those estimates. It does not start a new audio generator on each webcam frame; it updates one immutable `AudioControl` value consumed by the continuous synth stream. Tracking loss or bow stop changes that control to inactive so the release envelope can silence the voice.

## Local persistence and privacy

Settings, calibration, and up to 50 recent session summaries are JSON files in the user configuration directory. `AIR_VIOLIN_HOME` can override it. MediaPipe inference remains local. The recorder is used only after explicit `R` or `E` keyboard input. No cloud service or account is part of the runtime architecture.

## Verification boundaries

Automated tests cover synthetic landmarks, calibrated geometry, bow movement, offline audio blocks, practice scoring, renderer output, fake-device startup/shutdown, and legacy behavior. They do not replace a real webcam/audio/display test. The build environment did not provide a camera, PortAudio, or Linux EGL/GL libraries, so physical integration and end-to-end latency remain unverified.
