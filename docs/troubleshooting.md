# Troubleshooting

## The app says no camera was found

1. Run `python -m hand_tracker --list-cameras`.
2. Try a specific index, such as `python -m hand_tracker --camera 1`.
3. Close other applications that may own the webcam and check operating-system camera privacy permissions.
4. Confirm that the camera delivers frames in another application. Virtual webcams can use a different index.
5. If the camera was connected after launch, quit and restart the studio.

The camera selector probes indices that currently produce a real frame. An index can exist in the operating system but still fail this check.

## Camera opens, but hands are not tracked

- Keep both hands and the upper body in frame, with fingers separated from the background.
- Improve even front lighting; avoid backlighting and motion blur.
- Use a stable camera angle and do not change zoom/framing after calibration.
- Check handedness and mirror mode in Settings. Changing either clears calibration anchors.
- Re-capture **N**, **B**, **1**, and **2**. Keep both endpoints separated and inside the image.
- The fingerboard is a calibrated 2D map; it cannot compensate for hidden fingers or recover physical depth.

## `libGL.so.1` or `libEGL.so.1` is missing

These are operating-system graphics dependencies, not Python modules. On common Debian/Ubuntu releases, install `libgl1` and `libegl1`, then retry. Other distributions use different packages. The MediaPipe model runtime may require EGL even when only the camera-processing thread uses the model.

## Audio output is unavailable

1. Verify that speakers/headphones are connected and selected as the system output.
2. On Linux, install the system PortAudio library (commonly `libportaudio2`) and restart the process.
3. In Settings, press **A** to retry/test, then **D** to cycle detected output devices.
4. Check that the application is not muted with **Space** in live/practice.
5. Confirm the Python `sounddevice` package imports in the active virtual environment.

The UI can still show camera and tracking feedback if output fails, but it cannot play synthesized audio without a working device. Offline audio tests do not require PortAudio.

## Notes jump or string selection is unstable

- Recalibrate after changing camera position, mirror, or handedness.
- Make the nut-to-bridge anchors farther apart.
- Move the hand more deliberately along the fingerboard axis and reduce sideways drift.
- Improve lighting so PIP joints and fingertips are visible.
- If a curled fingertip is occluded, the system may infer an open string or another finger. This is an inherent limitation of 2D webcam tracking.

## The bow does not start sound, or sound continues briefly after stopping

- Capture a clearly separated bow start/end axis and keep the hand visible during strokes.
- Move the wrist along the calibrated axis, not only toward/away from the camera.
- A 100 ms movement grace and approximately 115 ms release envelope are intentional to avoid chattering/clicks. A brief tail after the bow stops is expected.
- If the bow hand is occluded but the forearm/wrist remains visible, pose landmarks may help; the fingerboard hand must still be tracked for a note.

## The standalone Windows app shows an error dialog or will not start

The one-file Windows build bundles Python, the declared package dependencies, and the model assets. It still requires a working webcam, Windows camera privacy permission, and a local audio output. If the camera is missing/blocked or a native component fails to load, the app shows a startup dialog; connect/enable the device and relaunch. If a model-missing error appears, re-download the executable from the official [Releases page](https://github.com/saadati-mohammad/hand-tracker/releases/latest) rather than installing packages manually. The executable is unsigned, so SmartScreen may show a first-run warning; only use a copy obtained from the official repository.

## The application window does not open

Install/use the GUI-enabled `opencv-contrib-python` package rather than a headless-only build. On Linux, a desktop display server and the appropriate OpenCV GL dependencies must be present. A headless server can run unit tests and render frames to arrays, but cannot display the interactive window.

## Video/export output

Recording is off until **R** is pressed; landmark export is off until **E** is pressed. Files are written to `recordings/` or the directory passed with `--outdir`. Check free disk space and folder permissions. The video contains camera frames only; it does not contain a captured audio track.
