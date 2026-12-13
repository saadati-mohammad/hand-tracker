# Calibration and the 2D instrument map

Air Violin Studio stores four normalized camera-image anchors: fingerboard nut, fingerboard bridge, bow start, and bow end. They are specific to the current camera framing, mirror mode, and playing posture. No metric depth is inferred or persisted.

## Capture the anchors

1. Place the camera so both hands and the upper body remain visible while playing. Keep the camera and chair/standing position fixed.
2. Press **C** from the welcome or live screen.
3. Put the instrument-hand index fingertip at the intended virtual nut and press **N**.
4. Move the fingertip along the intended virtual neck to the bridge end and press **B**. The two points must be separated by at least 5.5% of the normalized image diagonal-axis length; the UI rejects anchors that are too close.
5. Move the bow wrist along a comfortable stroke. Press **1** at one end and **2** at the other. Keep the stroke inside the camera view.
6. Press **S** to persist the profile. Press **A** to test the A4 audio output or **R** to clear anchors.

For a left-handed player, change **H** in Settings first, then capture the new instrument-hand and bow-hand axes. Changing handedness or mirror mode clears the saved anchors because the previous coordinates/roles no longer describe the same setup.

## How the fingerboard is interpreted

The vector from nut to bridge defines the continuous pitch axis. A perpendicular vector defines four string lanes. In standard tuning the open strings are G3, D4, A4, and E5. Individual index, middle, ring, and pinky PIP angles plus fingertip proximity to a lane form an inferred contact score. If no bent-finger candidate clears the threshold, palm position selects an open string.

For a stopped-string coordinate `x` on a virtual string length `L`, the ideal-string relationship is used:

```text
f / f0 = L / (L - x)
semitones = -12 * log2(1 - x/L)
```

The pitch stays continuous; note labels round only for display and practice targets. The four tuning MIDI values can be changed from Settings presets or directly in the local settings JSON.

## How the bow is interpreted

The bow axis is the vector from the first bow anchor to the second. The bow wrist's projected displacement along that axis estimates direction and speed. An exponential moving average reduces jitter; motion gates sound, and a short movement grace plus the audio release envelope prevents an abrupt click at bow reversal. If a hand landmark is briefly absent, a visible pose wrist can estimate arm movement, but a missing fingerboard hand still releases the note.

Thumb-index distance is mapped to an expression/pressure proxy. It is not a force sensor and must not be read as physical bow pressure.

## When to recalibrate

Recalibrate after moving the camera, changing mirror/handedness, sitting/standing in a different position, or changing the intended virtual instrument position. A short fingerboard axis magnifies tracking error; a longer, well-separated set of anchors improves the 2D coordinate scale.

## Limitations

A monocular RGB webcam cannot determine true depth, touch, string pressure, bow friction, or which surface is physically contacting which. The system uses normalized 2D coordinates and visible landmark bending as proxies. Occlusion, poor light, unusual camera angles, and hands leaving the frame can cause missed or false contacts. Use the preview, tracking indicator, and calibration message as guidance; no calibration can make the camera measure data it does not observe.
