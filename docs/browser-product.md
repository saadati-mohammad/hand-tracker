# Air Violin Studio — browser product

The repository now contains two deliberately separate experiences:

- The **Python desktop application** remains the full local desktop product, including its existing release and tools.
- The **browser app** lives in `web/`, is a client-only Vite/React application, and is intended to run from HTTPS on phones, laptops, and desktop browsers. A Python install, local server, or separate app is not a user prerequisite.

The browser app is not a thin landing page: after a user gesture it can request the camera, show a live preview, run hand tracking in a worker, map the two hands to virtual fingering and bow movement, synthesize sound with Web Audio, and provide calibration, practice, settings, touch play, and a local session history.

## Start and verify locally

```bash
npm ci
npm run dev
```

The camera is available on secure origins (HTTPS, or the browser's localhost exception). Touch play does not need camera access. For checks and a production build:

```bash
npm run typecheck
npm test -- --run
npm run build
```

`npm run build` copies the pinned MediaPipe WASM runtime and the repository's `.task` models into `web/public/` before Vite builds. Generated model/WASM copies are ignored by Git; source models remain in `assets/` and the WASM runtime comes from the pinned npm dependency. Vercel uses the repository root, `npm ci`, `npm run build`, and `web/dist` (`vercel.json`). No API route or Python service is required.

## Browser data flow and privacy boundary

1. A user explicitly starts camera play; `getUserMedia` requests video with `audio: false`.
2. The UI displays that stream locally. A worker receives downsampled image bitmaps and runs the MediaPipe hand task. Optional arm/pose help is user-controlled and loads only when enabled.
3. Landmark coordinates are interpreted in the browser and sent to Web Audio control nodes. Camera frames and landmarks are not posted to an application server, and no microphone is requested.
4. Calibration, preferences, language, and the last 20 compact session summaries are stored in browser `localStorage`. They do not sync to another device or account. The clear-data action removes studio settings, calibration, consent state, and session history while intentionally retaining the interface language.
5. The service worker caches the app shell and caches static JS/CSS/model/WASM resources after they are requested. It does **not** cache camera frames. The hand model is needed for air play; pose assistance is optional.

The app must still download its HTML/JS and local-origin model/runtime files. "On-device" means live camera data is not sent to the server; it does not mean the initial web page has no network traffic. Browser storage can be cleared or disabled by the user/browser, in which case the in-memory experience remains usable but preferences/history may not persist.

## Ported instrument behavior

The TypeScript implementation in `web/src/violin/geometry.ts` follows the corresponding Python routines in `hand_tracker/instrument.py` and `hand_tracker/calibration.py`:

| Behavior | Browser implementation |
| --- | --- |
| Calibration | The same four normalized image anchors, coordinate bounds, minimum endpoint separation (`0.055`), fallback axes, and weighted mapping-quality estimate (`0.55` fingerboard / `0.45` bow; each axis saturates at `0.24`). |
| Hand roles | MediaPipe Left/Right labels are corrected according to whether the input preview is mirrored; physical instrument/bow-hand roles follow the selected handedness. Hand selection is by label, not detector order. Changing mirror mode or handedness clears the old camera-space calibration, as in the desktop studio. |
| Fingerboard | The calibrated axis is normalized; four lanes use `0.036 × axis length` spacing (minimum `0.004`). Finger candidates use the same 2D joint angle, bend proxy, in-range band, contact threshold (`0.24`), and confidence factors. Open-string fallback and the conservative second-string rule are retained. |
| Pitch | For position ratio `r`, the continuous stopped-string pitch is `openMidi - 12 × log2(1 - r)`, clamped to `0.88` of the calibrated length. Default open strings are MIDI `(55, 62, 69, 76)`; the down-a-tone and E-flat presets are also present. |
| Bow | Wrist projection onto the calibrated bow axis, smoothing `0.42`, movement threshold `0.065` axis-lengths/second, direction epsilon `0.0025`, maximum usable time gap `0.45 s`, recent-motion window `0.10 s`, confidence gate `0.45`, and normalized speed are ported. Pinch remains only a pressure/grip **proxy**, not measured force. |
| Vibrato | The same `0.55 s` rolling window, 48-sample cap, eight-sample minimum, reversal thresholds, depth cap of 45 cents, and 3–8 Hz range are implemented. |
| Play gate | The same quality expression `0.58 - 0.28 × sensitivity` gates notes, and bow motion is required for camera-play sound. Practice keeps the six desktop paths and the `55-cent` target tolerance; open-string practice follows the selected tuning. |

Python's ties-to-even rounding for MIDI labels and lane selection is implemented in `web/src/rounding.ts`; it is not replaced with JavaScript's default half-up `Math.round` at those musical boundaries.

### What is intentionally different in a browser

- The webcam request asks for an ideal `960 × 540`, up to 30 FPS, but frames are reduced to at most 640 pixels wide and submitted no faster than about 19.2 times per second. Device, lighting, browser scheduling, and CPU load determine the actual rate. The desktop capture path is not forced through this browser budget.
- MediaPipe hand inference uses the pinned `@mediapipe/tasks-vision` 1.4.0 WASM runtime with the CPU delegate. Pose help is optional and also uses CPU. It is not currently selecting a browser GPU delegate.
- Web Audio uses native browser oscillators: 16 harmonics, the same broad harmonic-weight and bow-control ideas, pitch glide, vibrato, bow noise, smooth level changes, a restrained feedback delay, and optional second voice. Browser DSP and scheduling are not a sample-for-sample port of the Python/NumPy renderer. In particular, the browser's single delay network does not duplicate the Python renderer's two differently timed stereo delay lines. No spectral/correlation or perceived-timbre equivalence test has been run.
- Touch play is a browser-only fallback. It uses the same continuous stopped-string equation over a shorter virtual range and does not imply that the camera saw a hand.
- `MediaPipe PoseLandmarker` is loaded on demand, rather than always at page start, to limit first-use download and CPU cost.

## Desktop scope that is not a browser feature

No desktop file or v2.1.0 release behavior has been removed by this web work. This browser product ports the instrument path—hand roles, fingerboard calibration, bow motion, note interpretation, sound, and practice—not every capability of the repository's generic Python tracker. In particular, raw video recording, CSV/JSON landmark export, the generic face/body-tracking and posture/gesture statistics, desktop device-index controls, and desktop keyboard workflow remain desktop-only; they are not silently substituted with browser approximations. Browser camera access is intentionally ephemeral and no recording/export feature is exposed here.

## Precision and validation status

Unit tests cover representative calibration, hand-role, stopped-string pitch, tuning, bow motion, note gate/audio-control, MIDI rounding, practice targets/tolerance, and local session persistence. These tests check algorithmic cases, not live recognition accuracy. They are not a full cross-runtime harness that feeds every possible vector through Python and TypeScript side-by-side.

A real camera, mobile Safari/Chrome device, speaker, and browser automation runtime were not available for this implementation pass. Therefore:

- hand landmark quality, end-to-end latency/FPS, calibration accuracy, camera permission behavior across devices, and audible timbre have **not** been measured on hardware;
- no numerical claim of recognition accuracy or audio equivalence is made;
- a successful typecheck/test/build or static deployment check must not be presented as proof of camera/audio operation on every device.

The four-anchor system is still normalized 2D geometry from a single RGB camera; it cannot measure physical string contact, depth, pressure, or bow force. Users must recalibrate for their camera angle and playing posture. Browser support also depends on secure-context camera APIs, Web Workers, MediaPipe WASM, and Web Audio being available.
