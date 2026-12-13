# User guide

## Start a session

Launch `python -m hand_tracker` (or `air-violin` after installation), or use the [Windows one-file app](standalone.md). The camera preview appears on the welcome screen so you can check framing before playing. The application processes frames on the device. Press **Enter** for free play, **P** for practice, **C** for calibration, or **S** for settings. **Q** exits from any screen; **Esc** returns to Welcome from other screens and quits when already on Welcome. Clicking the window's native **X** also exits and cleans up the camera/audio resources.

Frame the upper body, both hands, and elbows. Keep the camera stable, use even light, and leave some space around your hands. The preview is mirrored by default; the **M** setting changes that behavior and clears calibration.

## Playing posture and mapping

- The fingerboard hand is the physical left hand for the default right-handed setup; the bow hand is the physical right hand. Press **H** in settings to swap them.
- Calibrate the intended virtual nut and bridge positions with the fingerboard index fingertip. These define a 2D axis in the camera image, not a physical violin neck measurement.
- Bend one finger near a string lane to infer a stopped note. If no fingertip contact candidate is reliable, the palm selects an open string. Pitch changes continuously along the calibrated axis.
- Move the bow wrist along its calibrated line. Direction follows movement along the first-to-second anchor. Speed controls loudness and brightness. A stationary bow releases the sound.
- The thumb-index spacing affects a grip/pressure *proxy*. The webcam cannot sense force or bow friction.

See [calibration.md](calibration.md) for the step-by-step setup and failure modes.

## Practice

In the Practice Studio, choose **0** free play, **1** open strings, **2** G major, **3** D major, **4** A natural minor, or **5** chromatic. Use **+/-** to adjust tempo and **M** to toggle the metronome. The open-string sequence follows the current tuning. The target indicator advances when the estimated pitch is within 55 cents of the target.

The feedback is calculated from the hand/fingerboard model; it is not microphone-based tuning analysis. There is no score reader, MIDI/MusicXML import, drone accompaniment, session replay, or guided vibrato curriculum in this release.

## Screen controls

### Live performance

- **Space** mutes or unmutes.
- **+/-** adjusts master volume.
- **R** explicitly starts/stops camera video recording.
- **E** explicitly starts/stops landmark CSV/JSON export.
- **V** opens the session summary.
- **C**, **P**, and **S** open calibration, practice, and settings.

The camera recording contains the camera frames, not a synchronized audio track. Recording is off by default.

### Calibration

**N** captures the virtual nut, **B** the bridge, **1** the bow start, **2** the bow end, **S** saves, **A** plays an A4 audio test (or retries audio), and **R** clears anchors.

### Settings

**H** changes handedness, **M** changes mirroring, **C** cycles probed cameras, **D** cycles output devices, **U** cycles three open-string tuning presets, **T/Y** raises/lowers master pitch by five cents, **+/-** changes volume, **[/]** changes reverb, **,/.** lowers/raises tracking sensitivity, **B** cycles audio buffer sizes, **F** cycles sample rates, **L** toggles fingertip landmark display, and **A** tests/retries audio. Audio changes restart the output stream; small buffers can be less stable on some drivers. Higher tracking sensitivity accepts weaker landmark confidence (and may increase false notes); lower sensitivity requires steadier detections.

## Summary and local data

The session summary reports duration, time spent bowing, note transitions, bow direction changes, an estimated mean distance from the nearest semitone, vibrato detections, and string usage. These are application estimates from mapped hand motion, not objective measurements of physical intonation or bow technique.

Settings and calibration are local JSON files. Recent session summaries are kept locally (up to 50). Source runs store video and landmark exports under `recordings/`; the standalone Windows app uses `%APPDATA%/Air Violin Studio/recordings`. Exports are created only when their respective controls are activated.
