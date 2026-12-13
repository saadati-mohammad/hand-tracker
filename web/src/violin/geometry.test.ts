import { describe, expect, it } from "vitest";
import { BowMotionTracker, FingerboardInterpreter, MusicController, calibrationComplete, captureAnchor, correctedHandedness, emptyBowMovement, fingerboardReady, handConfidence, handForSide, touchMidi } from "./geometry";
import { midiName, midiToHz } from "../practice";
import { roundTiesToEven } from "../rounding";
import { emptyCalibration, DEFAULT_SETTINGS } from "../persistence";
import type { DetectedHand } from "../types";

function profileReady() {
  let profile = emptyCalibration("right");
  profile = captureAnchor(profile, "nut", [0.2, 0.5]);
  profile = captureAnchor(profile, "bridge", [0.8, 0.5]);
  profile = captureAnchor(profile, "bow-start", [0.2, 0.75]);
  profile = captureAnchor(profile, "bow-end", [0.8, 0.75]);
  return profile;
}

function handAt(x: number, y = 0.5, handedness = "Left"): DetectedHand {
  return {
    handedness,
    score: 0.99,
    landmarks: Array.from({ length: 21 }, (_, index) => ({ x: x + index * 0.0001, y: y + index * 0.0001, z: 0 })),
  };
}

describe("calibration and hand roles", () => {
  it("uses the same four normalized anchors and completion threshold as the desktop mapping", () => {
    const profile = profileReady();
    expect(fingerboardReady(profile)).toBe(true);
    expect(calibrationComplete(profile)).toBe(true);
    expect(profile.handedness).toBe("right");
  });

  it("rejects calibration points that are too close to the first point", () => {
    const profile = captureAnchor(emptyCalibration(), "nut", [0.2, 0.5]);
    expect(() => captureAnchor(profile, "bridge", [0.24, 0.52])).toThrow("too-close");
    expect(() => captureAnchor(profile, "bridge", [2, 0.5])).toThrow("outside-image");
  });

  it("matches mirrored and unmirrored hand labels to the selected physical hand", () => {
    const hands = [handAt(0.3, 0.5, "Right"), handAt(0.7, 0.5, "Left")];
    expect(correctedHandedness("Left", true)).toBe("Left");
    expect(correctedHandedness("Left", false)).toBe("Right");
    expect(handForSide(hands, "Left", true)).toBe(hands[1]);
    expect(handForSide(hands, "Left", false)).toBe(hands[0]);
    expect(handConfidence(hands[0])).toBe(1);
  });
});

describe("virtual fingerboard pitch", () => {
  it("uses the desktop stopped-string equation: halfway to the bridge is one octave", () => {
    const profile = profileReady();
    const interpreter = new FingerboardInterpreter();
    expect(interpreter.pitchAt([0.2, 0.5], 0, profile)).toBeCloseTo(55, 8);
    expect(interpreter.pitchAt([0.5, 0.5], 0, profile)).toBeCloseTo(67, 8);
  });

  it("changes string tuning without changing pitch geometry", () => {
    const profile = profileReady();
    const interpreter = new FingerboardInterpreter([53, 60, 67, 74]);
    expect(interpreter.pitchAt([0.2, 0.5], 0, profile)).toBe(53);
    expect(interpreter.pitchAt([0.2, 0.5], 3, profile)).toBe(74);
  });

  it("keeps the open-string and touch mapping musically calibrated", () => {
    expect(midiName(69)).toBe("A4");
    expect(midiToHz(69)).toBeCloseTo(440, 8);
    expect(touchMidi(55, 0)).toBe(55);
    expect(touchMidi(55, 1)).toBeCloseTo(55 + -12 * Math.log2(0.45), 8);
  });

  it("matches Python's ties-to-even rounding at note boundaries", () => {
    expect(roundTiesToEven(0.5)).toBe(0);
    expect(roundTiesToEven(1.5)).toBe(2);
    expect(roundTiesToEven(-1.5)).toBe(-2);
    expect(midiName(60.5)).toBe("C4");
    expect(midiName(61.5)).toBe("D4");
    expect(midiName(62.5)).toBe("D4");
  });
});

describe("bow and audio control", () => {
  it("detects calibrated wrist travel and retains bow direction", () => {
    const profile = profileReady();
    const tracker = new BowMotionTracker();
    const first = tracker.update(handAt(0.2, 0.75, "Right"), profile, 1, null, "Right");
    const second = tracker.update(handAt(0.4, 0.75, "Right"), profile, 1.1, null, "Right");
    expect(first.active).toBe(false);
    expect(second.active).toBe(true);
    expect(second.direction).toBe(1);
    expect(second.speed).toBeGreaterThan(0);
    expect(second.confidence).toBeGreaterThan(0.8);
  });

  it("soft-resets bow velocity when a stick marker disappears and falls back to hand tracking", () => {
    const profile = profileReady();
    const tracker = new BowMotionTracker();
    const marker = (x: number) => ({ x, y: 0.75, confidence: 0.95 });
    tracker.update(handAt(0.2, 0.75, "Right"), profile, 1, null, "Right", marker(0.2), "hybrid");
    const markerStroke = tracker.update(handAt(0.4, 0.75, "Right"), profile, 1.1, null, "Right", marker(0.4), "hybrid");
    expect(markerStroke.active).toBe(true);
    const fallback = tracker.update(handAt(0.68, 0.75, "Right"), profile, 1.14, null, "Right", null, "hybrid");
    expect(fallback.active).toBe(false);
    expect(fallback.speed).toBe(0);
    const nextHandStroke = tracker.update(handAt(0.78, 0.75, "Right"), profile, 1.2, null, "Right", null, "hybrid");
    expect(nextHandStroke.active).toBe(true);
    expect(nextHandStroke.direction).toBe(1);
  });

  it("requires a moving bow for audible play and applies the saved tuning offset", () => {
    const controller = new MusicController();
    const finger = {
      midi: 69,
      frequency: 440,
      noteName: "A4",
      stringIndex: 2,
      stringName: "A",
      finger: "index",
      confidence: 1,
      vibratoCents: 0,
      vibratoRate: 5,
      secondaryMidi: null,
    };
    const bow = { active: true, direction: 1, speed: 0.6, velocity: 0.6, acceleration: 0, pressureProxy: 0.5, confidence: 1 };
    const settings = { ...DEFAULT_SETTINGS, tuningCents: 25 };
    const [state, audio] = controller.update(finger, bow, 1, settings);
    expect(state.playing).toBe(true);
    expect(state.noteLabel).toBe("A4");
    expect(audio.frequency).toBeCloseTo(midiToHz(69.25), 8);
    const [quiet] = controller.update(finger, emptyBowMovement(), 1.1, settings);
    expect(quiet.playing).toBe(false);
  });
});
