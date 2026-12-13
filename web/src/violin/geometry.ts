import type {
  AudioControl,
  BowMovement,
  CalibrationAnchor,
  CalibrationProfile,
  DetectedHand,
  FingerNote,
  Handedness,
  HandSide,
  Landmark,
  PerformanceState,
  PoseWrists,
  StudioSettings,
  TrackingMode,
  Vec2,
} from "../types";
import { midiName, midiToHz } from "../practice";
import { roundTiesToEven } from "../rounding";

export const VIOLIN_STRINGS = ["G", "D", "A", "E"] as const;
export const OPEN_STRING_MIDI = [55, 62, 69, 76] as const;
export const TUNINGS = {
  standard: OPEN_STRING_MIDI,
  down: [53, 60, 67, 74],
  "eb-flat": [55, 62, 69, 75],
} as const;

const FINGER_LANDMARKS = {
  index: [5, 6, 8],
  middle: [9, 10, 12],
  ring: [13, 14, 16],
  pinky: [17, 18, 20],
} as const;

export const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [17, 18], [18, 19], [19, 20], [0, 17],
] as const;

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

export function distance(a: Vec2, b: Vec2): number {
  return Math.hypot(b[0] - a[0], b[1] - a[1]);
}

export function fingerboardReady(profile: CalibrationProfile): boolean {
  return Boolean(profile.instrumentNut && profile.instrumentBridge && distance(profile.instrumentNut, profile.instrumentBridge) >= 0.055);
}

export function bowReady(profile: CalibrationProfile): boolean {
  return Boolean(profile.bowStart && profile.bowEnd && distance(profile.bowStart, profile.bowEnd) >= 0.055);
}

export function calibrationComplete(profile: CalibrationProfile): boolean {
  return fingerboardReady(profile) && bowReady(profile);
}

export function calibrationQuality(profile: CalibrationProfile): number {
  let quality = 0;
  if (fingerboardReady(profile)) quality += 0.55 * Math.min(1, distance(profile.instrumentNut!, profile.instrumentBridge!) / 0.24);
  if (bowReady(profile)) quality += 0.45 * Math.min(1, distance(profile.bowStart!, profile.bowEnd!) / 0.24);
  return roundTiesToEven(quality * 1000) / 1000;
}

export function virtualFingerboard(profile: CalibrationProfile): { start: Vec2; end: Vec2; calibrated: boolean } {
  if (fingerboardReady(profile)) return { start: profile.instrumentNut!, end: profile.instrumentBridge!, calibrated: true };
  return { start: [0.19, 0.57], end: [0.68, 0.57], calibrated: false };
}

export function virtualBowAxis(profile: CalibrationProfile): { start: Vec2; end: Vec2; calibrated: boolean } {
  if (bowReady(profile)) return { start: profile.bowStart!, end: profile.bowEnd!, calibrated: true };
  return { start: [0.22, 0.48], end: [0.78, 0.48], calibrated: false };
}

export function captureAnchor(profile: CalibrationProfile, anchor: CalibrationAnchor, point: Vec2): CalibrationProfile {
  const [x, y] = point;
  if (![x, y].every(Number.isFinite) || x < -0.25 || x > 1.25 || y < -0.25 || y > 1.25) {
    throw new Error("outside-image");
  }
  const start = anchor === "bridge" ? profile.instrumentNut : anchor === "bow-end" ? profile.bowStart : null;
  if (start && distance(start, point) < 0.055) throw new Error("too-close");
  const field: Record<CalibrationAnchor, keyof CalibrationProfile> = {
    nut: "instrumentNut",
    bridge: "instrumentBridge",
    "bow-start": "bowStart",
    "bow-end": "bowEnd",
  };
  return { ...profile, [field[anchor]]: [x, y] as Vec2, updatedAt: Date.now() };
}

export function correctedHandedness(label: string, mirroredInput = true): string {
  if (label !== "Left" && label !== "Right") return "";
  if (mirroredInput) return label;
  return label === "Left" ? "Right" : "Left";
}

export function violinHandSide(handedness: Handedness): HandSide {
  return handedness === "left" ? "Right" : "Left";
}

export function bowHandSide(handedness: Handedness): HandSide {
  return handedness === "left" ? "Left" : "Right";
}

export function validHand(hand: DetectedHand | null | undefined): hand is DetectedHand {
  return Boolean(hand && hand.landmarks.length >= 21 && hand.landmarks.slice(0, 21).every(
    (point) => Number.isFinite(point.x) && Number.isFinite(point.y),
  ));
}

export function handConfidence(hand: DetectedHand | null | undefined): number {
  if (!validHand(hand)) return 0;
  return hand.landmarks.slice(0, 21).filter((point) => point.x >= -0.05 && point.x <= 1.05 && point.y >= -0.05 && point.y <= 1.05).length / 21;
}

export function handForSide(
  hands: DetectedHand[],
  side: HandSide,
  mirroredInput = true,
): DetectedHand | null {
  return hands.find((hand) => correctedHandedness(hand.handedness, mirroredInput) === side && validHand(hand)) ?? null;
}

function point(point: Landmark): Vec2 {
  return [point.x, point.y];
}

function palmCenter(hand: DetectedHand): Vec2 {
  const indices = [0, 5, 9, 13, 17];
  return [
    indices.reduce((sum, index) => sum + hand.landmarks[index].x, 0) / indices.length,
    indices.reduce((sum, index) => sum + hand.landmarks[index].y, 0) / indices.length,
  ];
}

function unitAxis(start: Vec2, end: Vec2): [number, number, number] {
  const dx = end[0] - start[0];
  const dy = end[1] - start[1];
  const length = Math.hypot(dx, dy);
  return length < 1e-6 ? [1, 0, 1] : [dx / length, dy / length, length];
}

function angleAt(a: Landmark, b: Landmark, c: Landmark): number {
  const ax = a.x - b.x;
  const ay = a.y - b.y;
  const cx = c.x - b.x;
  const cy = c.y - b.y;
  const first = Math.hypot(ax, ay);
  const second = Math.hypot(cx, cy);
  if (first < 1e-8 || second < 1e-8) return 180;
  return Math.acos(clamp((ax * cx + ay * cy) / (first * second), -1, 1)) * (180 / Math.PI);
}

interface FingerCandidate {
  contact: number;
  finger: string;
  stringIndex: number;
  tip: Vec2;
  calibrated: boolean;
}

class VibratoEstimator {
  private samples: Array<[number, number]> = [];
  private finger: string | null = null;
  private readonly windowSeconds = 0.55;

  reset(): void {
    this.samples = [];
    this.finger = null;
  }

  update(midi: number, now: number, finger: string): [number, number] {
    if (finger !== this.finger) {
      this.samples = [];
      this.finger = finger;
    }
    this.samples.push([now, midi]);
    if (this.samples.length > 48) this.samples.shift();
    while (this.samples.length && now - this.samples[0][0] > this.windowSeconds) this.samples.shift();
    if (this.samples.length < 8) return [0, 5];

    const values = this.samples.map((sample) => sample[1]);
    const differences = values.slice(1).map((value, index) => value - values[index]);
    const significant = differences.map((delta) => delta > 0.025 ? 1 : delta < -0.025 ? -1 : 0).filter(Boolean);
    let turns = 0;
    for (let index = 1; index < significant.length; index += 1) {
      if (significant[index] !== significant[index - 1]) turns += 1;
    }
    const duration = Math.max(this.samples.at(-1)![0] - this.samples[0][0], 1e-3);
    if (turns < 3 || duration < 0.16) return [0, 5];
    const depth = clamp(((Math.max(...values) - Math.min(...values)) / 2) * 100, 0, 45);
    return [depth, clamp(turns / (2 * duration), 3, 8)];
  }
}

export class FingerboardInterpreter {
  private tuning: readonly number[];
  private readonly maxPositionRatio = 0.88;
  private vibrato = new VibratoEstimator();

  constructor(tuning: readonly number[] = OPEN_STRING_MIDI) {
    if (tuning.length !== 4) throw new Error("Violin tuning must contain exactly four open-string notes.");
    this.tuning = [...tuning];
  }

  setTuning(tuning: readonly number[]): void {
    if (tuning.length !== 4) throw new Error("Violin tuning must contain exactly four open-string notes.");
    this.tuning = [...tuning];
  }

  private coordinates(point: Vec2, profile: CalibrationProfile) {
    const { start, end, calibrated } = virtualFingerboard(profile);
    const [ux, uy, length] = unitAxis(start, end);
    const vx = -uy;
    const vy = ux;
    const dx = point[0] - start[0];
    const dy = point[1] - start[1];
    const along = dx * ux + dy * uy;
    const across = dx * vx + dy * vy;
    const spacing = Math.max(length * 0.036, 0.004);
    const rawIndex = across / spacing + 1.5;
    const stringIndex = Math.trunc(clamp(roundTiesToEven(rawIndex), 0, 3));
    const stringOffset = (stringIndex - 1.5) * spacing;
    const lateralError = Math.abs(across - stringOffset);
    const stringConfidence = clamp(1 - lateralError / (spacing * 1.5), 0, 1);
    return { along, stringIndex, stringConfidence, length, calibrated };
  }

  pitchAt(point: Vec2, stringIndex: number, profile: CalibrationProfile): number {
    const { start, end } = virtualFingerboard(profile);
    const [ux, uy, length] = unitAxis(start, end);
    const along = (point[0] - start[0]) * ux + (point[1] - start[1]) * uy;
    const ratio = clamp(along / length, 0, this.maxPositionRatio);
    const semitones = -12 * Math.log2(Math.max(1 - ratio, 1e-6));
    return this.tuning[stringIndex] + semitones;
  }

  update(hand: DetectedHand | null, profile: CalibrationProfile, now: number): FingerNote | null {
    if (!validHand(hand)) {
      this.vibrato.reset();
      return null;
    }
    const confidence = handConfidence(hand);
    const candidates: FingerCandidate[] = [];
    for (const [finger, [mcpIndex, pipIndex, tipIndex]] of Object.entries(FINGER_LANDMARKS)) {
      const tip = point(hand.landmarks[tipIndex]);
      const { along, stringIndex, stringConfidence, length, calibrated } = this.coordinates(tip, profile);
      const angle = angleAt(hand.landmarks[mcpIndex], hand.landmarks[pipIndex], hand.landmarks[tipIndex]);
      const bend = clamp((164 - angle) / 52, 0, 1);
      const inRange = along >= -0.03 * length && along <= 0.91 * length;
      candidates.push({ contact: bend * stringConfidence * (inRange ? 1 : 0), finger, stringIndex, tip, calibrated });
    }

    const pressed = candidates.filter((candidate) => candidate.contact >= 0.24);
    let midi: number;
    let stringIndex: number;
    let finger: string;
    let quality: number;
    let secondaryMidi: number | null = null;
    if (pressed.length) {
      const best = pressed.reduce((winner, candidate) => candidate.contact > winner.contact ? candidate : winner);
      finger = best.finger;
      stringIndex = best.stringIndex;
      midi = this.pitchAt(best.tip, stringIndex, profile);
      quality = confidence * (0.55 + 0.45 * best.contact);
      if (!best.calibrated) quality *= 0.72;
      const extras = pressed.filter((candidate) => candidate !== best && candidate.stringIndex !== stringIndex && candidate.contact >= 0.76);
      if (fingerboardReady(profile) && quality >= 0.88 && extras.length) {
        const second = extras.reduce((winner, candidate) => candidate.contact > winner.contact ? candidate : winner);
        secondaryMidi = this.pitchAt(second.tip, second.stringIndex, profile);
      }
    } else {
      const { stringIndex: openString, stringConfidence, calibrated } = this.coordinates(palmCenter(hand), profile);
      stringIndex = openString;
      midi = this.tuning[stringIndex];
      finger = "open";
      quality = confidence * (0.48 + 0.22 * stringConfidence);
      if (!calibrated) quality *= 0.72;
    }

    const [vibratoCents, vibratoRate] = this.vibrato.update(midi, now, finger);
    return {
      midi,
      frequency: midiToHz(midi),
      noteName: midiName(midi),
      stringIndex,
      stringName: VIOLIN_STRINGS[stringIndex],
      finger,
      confidence: clamp(quality, 0, 1),
      vibratoCents,
      vibratoRate,
      secondaryMidi,
    };
  }
}

export class BowMotionTracker {
  private readonly smoothing: number;
  private readonly movementThreshold: number;
  private lastPosition: number | null = null;
  private lastTime: number | null = null;
  private speed = 0;
  private previousSpeed = 0;
  private direction = 0;
  private lastMotionTime: number | null = null;
  private lastSource: "marker" | "hand" | "pose" | "hybrid" | null = null;

  constructor(smoothing = 0.42, movementThreshold = 0.065) {
    this.smoothing = clamp(smoothing, 0, 0.95);
    this.movementThreshold = Math.max(0.01, movementThreshold);
  }

  reset(): void {
    this.lastPosition = null;
    this.lastTime = null;
    this.speed = 0;
    this.previousSpeed = 0;
    this.direction = 0;
    this.lastMotionTime = null;
    this.lastSource = null;
  }

  update(
    hand: DetectedHand | null,
    profile: CalibrationProfile,
    now: number,
    pose: PoseWrists | null,
    side: HandSide,
    markerPoint: { x: number; y: number; confidence: number } | null = null,
    trackingMode: TrackingMode = "hybrid",
  ): BowMovement {
    const handOk = validHand(hand);
    const markerOk = Boolean(markerPoint && Number.isFinite(markerPoint.confidence) && markerPoint.confidence >= 0.2);
    const posePoint = pose?.[side === "Left" ? "left" : "right"] ?? null;
    const poseVisibility = posePoint?.visibility ?? 1;
    const usablePose = Boolean(posePoint && Number.isFinite(poseVisibility) && poseVisibility >= 0.35);
    const wristPoseConfidence = usablePose ? clamp(poseVisibility, 0, 1) * 0.72 : 0;
    const normalizedPose = usablePose ? posePoint : null;
    if (!handOk && !normalizedPose && !markerOk) {
      this.reset();
      return emptyBowMovement();
    }

    const handPoint = handOk ? point(hand!.landmarks[0]) : null;
    let source: "marker" | "hand" | "pose" | "hybrid";
    let wrist: Vec2;
    if (markerOk && trackingMode === "hybrid" && handPoint) {
      source = "hybrid";
      wrist = [0.82 * markerPoint!.x + 0.18 * handPoint[0], 0.82 * markerPoint!.y + 0.18 * handPoint[1]];
    } else if (markerOk) {
      source = "marker";
      wrist = [markerPoint!.x, markerPoint!.y];
    } else if (handPoint && normalizedPose) {
      source = "hand";
      wrist = [0.78 * handPoint[0] + 0.22 * normalizedPose.x, 0.78 * handPoint[1] + 0.22 * normalizedPose.y];
    } else if (handPoint) {
      source = "hand";
      wrist = handPoint;
    } else {
      source = "pose";
      wrist = [normalizedPose!.x, normalizedPose!.y];
    }
    const { start, end, calibrated } = virtualBowAxis(profile);
    const [ux, uy, axisLength] = unitAxis(start, end);
    const position = wrist[0] * ux + wrist[1] * uy;
    let confidence = markerOk ? clamp(markerPoint!.confidence, 0, 1) : handOk ? handConfidence(hand) : wristPoseConfidence;
    if (source === "hybrid" && handOk) confidence = Math.min(1, 0.82 * confidence + 0.18 * handConfidence(hand));
    else if (handOk && normalizedPose && !markerOk) confidence = Math.min(1, 0.82 * confidence + 0.18 * wristPoseConfidence);
    if (!calibrated) confidence *= 0.7;

    const sourceChanged = this.lastSource !== null && source !== this.lastSource;
    this.lastSource = source;
    if (sourceChanged) {
      this.lastTime = now;
      this.lastPosition = position;
      this.speed = 0;
      this.previousSpeed = 0;
      this.direction = 0;
      this.lastMotionTime = null;
      return { ...emptyBowMovement(), confidence };
    }
    if (this.lastTime === null || this.lastPosition === null) {
      this.lastTime = now;
      this.lastPosition = position;
      return { ...emptyBowMovement(), confidence };
    }

    const dt = now - this.lastTime;
    if (dt <= 0 || dt > 0.45) {
      this.lastTime = now;
      this.lastPosition = position;
      this.speed = 0;
      this.previousSpeed = 0;
      return { ...emptyBowMovement(), confidence };
    }

    const delta = position - this.lastPosition;
    const velocity = Math.abs(delta) / Math.max(axisLength, 1e-6) / dt;
    const rawDirection = delta > 0 ? 1 : delta < 0 ? -1 : 0;
    this.previousSpeed = this.speed;
    this.speed = this.smoothing * this.speed + (1 - this.smoothing) * velocity;
    if (Math.abs(delta) / Math.max(axisLength, 1e-6) >= 0.0025 && rawDirection) this.direction = rawDirection;

    let pressure = markerOk ? 0.55 : 0.45;
    if (handOk && !markerOk) {
      const palmWidth = Math.max(distance(point(hand!.landmarks[5]), point(hand!.landmarks[17])), 1e-5);
      const pinchRatio = distance(point(hand!.landmarks[4]), point(hand!.landmarks[8])) / palmWidth;
      pressure = clamp((1.25 - pinchRatio) / 1.05, 0.15, 1);
    }
    if (velocity >= this.movementThreshold) this.lastMotionTime = now;
    const recentMotion = this.lastMotionTime !== null && now - this.lastMotionTime <= 0.1;
    const normalizedSpeed = clamp((this.speed - this.movementThreshold) / 0.9, 0, 1);
    const active = recentMotion && confidence >= 0.45;
    const acceleration = (this.speed - this.previousSpeed) / dt;
    this.lastTime = now;
    this.lastPosition = position;
    return {
      active,
      direction: active ? this.direction : 0,
      speed: active ? normalizedSpeed : 0,
      velocity: this.speed,
      acceleration,
      pressureProxy: pressure,
      confidence,
    };
  }
}

export function emptyBowMovement(): BowMovement {
  return { active: false, direction: 0, speed: 0, velocity: 0, acceleration: 0, pressureProxy: 0.45, confidence: 0 };
}

export function emptyPerformanceState(status: PerformanceState["status"] = "show-finger"): PerformanceState {
  return {
    playing: false,
    noteLabel: "— —",
    stringName: "—",
    finger: "—",
    midi: null,
    frequency: 0,
    bowDirection: 0,
    bowSpeed: 0,
    pressureProxy: 0,
    vibratoCents: 0,
    trackingQuality: 0,
    fingerConfidence: 0,
    status,
    secondaryNote: null,
  };
}

export class MusicController {
  state: PerformanceState = emptyPerformanceState();
  startedAt = performance.now() / 1000;
  playSeconds = 0;
  notesPlayed = 0;
  bowStrokes = 0;
  stringUsage: Record<string, number> = { G: 0, D: 0, A: 0, E: 0 };
  private lastActive = false;
  private lastNoteKey: string | null = null;
  private lastUpdate: number | null = null;
  private lastDirection = 0;

  update(finger: FingerNote | null, bow: BowMovement, now: number, settings: StudioSettings): [PerformanceState, AudioControl] {
    const dt = this.lastUpdate === null ? 0 : clamp(now - this.lastUpdate, 0, 0.25);
    this.lastUpdate = now;
    const minimumQuality = 0.58 - 0.28 * settings.sensitivity;
    const trackingQuality = Math.min(finger?.confidence ?? 0, bow.confidence);
    const trackingReady = Boolean(finger && finger.confidence >= minimumQuality);
    const playing = Boolean(trackingReady && bow.active && bow.speed > 0);
    const noteKey = finger ? `${finger.noteName}:${finger.stringName}` : null;

    if (playing && finger) {
      if (!this.lastActive || noteKey !== this.lastNoteKey) {
        this.notesPlayed += 1;
        this.stringUsage[finger.stringName] = (this.stringUsage[finger.stringName] ?? 0) + 1;
      }
      this.playSeconds += dt;
      if (bow.direction && this.lastDirection && bow.direction !== this.lastDirection) this.bowStrokes += 1;
      if (bow.direction) this.lastDirection = bow.direction;
    } else if (!bow.active) {
      this.lastDirection = 0;
    }
    this.lastActive = playing;
    this.lastNoteKey = noteKey;

    const status: PerformanceState["status"] = !finger
      ? "show-finger"
      : !trackingReady
        ? "steady-lock"
        : !bow.active
          ? "move-bow"
          : playing
            ? "bowing"
            : "tracking";
    const tunedMidi = finger ? finger.midi + settings.tuningCents / 100 : null;
    const secondaryMidi = finger?.secondaryMidi === null || finger?.secondaryMidi === undefined
      ? null
      : finger.secondaryMidi + settings.tuningCents / 100;
    const frequency = tunedMidi === null ? 440 : midiToHz(tunedMidi);
    const state: PerformanceState = {
      playing,
      noteLabel: tunedMidi === null ? "— —" : midiName(tunedMidi),
      stringName: finger?.stringName ?? "—",
      finger: finger?.finger ?? "—",
      midi: finger?.midi ?? null,
      frequency,
      bowDirection: bow.active ? bow.direction : 0,
      bowSpeed: bow.active ? bow.speed : 0,
      pressureProxy: bow.active ? bow.pressureProxy : 0,
      vibratoCents: finger?.vibratoCents ?? 0,
      trackingQuality,
      fingerConfidence: finger?.confidence ?? 0,
      status,
      secondaryNote: secondaryMidi !== null && playing ? midiName(secondaryMidi) : null,
    };
    const control: AudioControl = {
      frequency,
      secondaryFrequency: secondaryMidi !== null && playing ? midiToHz(secondaryMidi) : 0,
      active: playing,
      bowSpeed: playing ? bow.speed : 0,
      bowDirection: playing ? bow.direction : 0,
      pressureProxy: bow.pressureProxy,
      vibratoCents: playing && finger ? finger.vibratoCents : 0,
      vibratoRate: playing && finger ? finger.vibratoRate : 5,
      volume: settings.volume,
      reverb: settings.reverb,
    };
    this.state = state;
    return [state, control];
  }

  summary(): { durationSeconds: number; bowedSeconds: number; notesPlayed: number; bowDirectionChanges: number; stringsUsed: Record<string, number> } {
    return {
      durationSeconds: roundTiesToEven(Math.max(0, performance.now() / 1000 - this.startedAt) * 10) / 10,
      bowedSeconds: roundTiesToEven(this.playSeconds * 10) / 10,
      notesPlayed: this.notesPlayed,
      bowDirectionChanges: this.bowStrokes,
      stringsUsed: { ...this.stringUsage },
    };
  }
}

export function touchMidi(openMidi: number, progress: number): number {
  const ratio = clamp(progress, 0, 1) * 0.55;
  return openMidi - 12 * Math.log2(Math.max(1 - ratio, 1e-6));
}
