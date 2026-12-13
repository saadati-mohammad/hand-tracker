# Audio engine

## Design

`hand_tracker/audio.py` contains a deterministic `BowedStringSynth` and an `AudioEngine` wrapper. The UI/camera loop publishes an immutable `AudioControl` snapshot. `sounddevice`/PortAudio owns a separate stereo float32 output stream; the callback does not call OpenCV, MediaPipe, file I/O, or GUI code.

The current procedural voice has two possible string voices and 16 harmonics per voice. Harmonic amplitudes roll off with harmonic number. Spectral tilt increases with the bow-speed and grip/pressure proxies. The model also includes:

- continuous frequency updates with a 35 ms glide constant;
- a 20 ms attack and 115 ms release envelope;
- vibrato modulation from the repeated pitch-reversal estimate (3-8 Hz, up to 45 cents);
- low-level bow-noise energy while the bow is moving;
- a secondary-voice crossfade with a 12 ms exponential time constant when a double stop is added or removed;
- two short feedback-delay lines for a restrained stereo room tail;
- a short metronome click mixed into the output stream.

The synth defaults to 48 kHz and a 256-frame callback block (5.33 ms of audio per block). The block duration is not the end-to-end interaction latency. Device buffering, camera inference, scheduling, and display refresh add delay.

## Expression and physical limits

Bow speed controls output gain and spectral brightness. Thumb-index distance gives a calibrated *proxy* for grip/expression. Neither value is physical speed or force in SI units. Bow travel direction is inferred from the projected wrist displacement along a user-calibrated 2D axis. When no movement is detected, a smooth release prevents an indefinite note.

Pitch is continuous. The oscillator phase is retained through changes and bow reversals; a short pitch glide reduces abrupt transitions. The practice-note feedback uses the virtual fingerboard coordinate, not an audio input or microphone pitch detector.

## Timbre and assets

No SoundFont, sample library, or third-party recording is included. The additive bowed-string-inspired model is functional and expressive, but it is not as realistic as a licensed, multi-sampled violin. No external audio asset license is needed for the generated tones. Runtime dependencies retain their own upstream licenses.

## Devices and recovery

The default output device is selected by PortAudio. In Settings, **D** cycles devices returned by `sounddevice`; **A** retries the stream and plays an A4 test when successful; **B** cycles 128/256/512/1024-frame buffers; **F** cycles 44.1/48/96 kHz sample rates. These settings are persisted and changing rate or buffer restarts the stream. A requested rate may not be supported by a particular device, and smaller blocks can cause dropouts. If PortAudio cannot load or no output device is available, the app continues to render tracking/UI feedback but cannot send sound to speakers. The offline `render_offline()` API remains available for deterministic tests.

Common Linux setup requires an installed PortAudio shared library (often packaged as `libportaudio2`). On macOS/Windows, grant the appropriate system permissions and select a live output device. See [troubleshooting](troubleshooting.md).

## Offline performance measurements

In the build sandbox, the offline synth rendered 500 consecutive 256-frame stereo blocks at 48 kHz after 20 warm-up blocks. Mean synthesis time was **0.438 ms per block**, compared with a 5.333 ms block duration (about **12.2x real-time** for the isolated synth). A separate render-only run drew 100 live-screen frames with a synthetic 640x480 input into the 1280x760 canvas; mean renderer time was **13.70 ms/frame** (about **73.0 render-only FPS**).

Both are local `time.perf_counter()` microbenchmarks in this sandbox. The DSP result excludes PortAudio and hardware output; the renderer result excludes webcam capture, MediaPipe inference, HighGUI display/compositor timing, and audio. Neither is an end-to-end latency measurement or a promise for other systems.
