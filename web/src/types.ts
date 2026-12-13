export type Vec2 = readonly [number, number];
export type HandSide = "Left" | "Right";
export type Handedness = "right" | "left";
export type Language = "fa" | "en";
export type CameraFacing = "user" | "environment";

export interface Landmark {
  x: number;
  y: number;
  z?: number;
  visibility?: number;
  presence?: number;
}

export interface DetectedHand {
  landmarks: Landmark[];
  handedness: HandSide | string;
  score: number;
}

export interface PoseWrists {
  left: Landmark | null;
  right: Landmark | null;
}

export interface VisionSnapshot {
  hands: DetectedHand[];
  pose: PoseWrists | null;
  fps: number;
  timestamp: number;
}

export interface CalibrationProfile {
  instrumentNut: Vec2 | null;
  instrumentBridge: Vec2 | null;
  bowStart: Vec2 | null;
  bowEnd: Vec2 | null;
  handedness: Handedness;
  updatedAt: number | null;
}

export type CalibrationAnchor = "nut" | "bridge" | "bow-start" | "bow-end";

export interface StudioSettings {
  mirror: boolean;
  handedness: Handedness;
  cameraFacing: CameraFacing;
  volume: number;
  reverb: number;
  tuningCents: number;
  tuningPreset: "standard" | "down" | "eb-flat";
  sensitivity: number;
  poseAssist: boolean;
  showLandmarks: boolean;
  touchHints: boolean;
}

export interface FingerNote {
  midi: number;
  frequency: number;
  noteName: string;
  stringIndex: number;
  stringName: string;
  finger: string;
  confidence: number;
  vibratoCents: number;
  vibratoRate: number;
  secondaryMidi: number | null;
}

export interface BowMovement {
  active: boolean;
  direction: number;
  speed: number;
  velocity: number;
  acceleration: number;
  pressureProxy: number;
  confidence: number;
}

export interface PerformanceState {
  playing: boolean;
  noteLabel: string;
  stringName: string;
  finger: string;
  midi: number | null;
  frequency: number;
  bowDirection: number;
  bowSpeed: number;
  pressureProxy: number;
  vibratoCents: number;
  trackingQuality: number;
  fingerConfidence: number;
  status: string;
  secondaryNote: string | null;
}

export interface AudioControl {
  frequency: number;
  secondaryFrequency: number;
  active: boolean;
  bowSpeed: number;
  pressureProxy: number;
  vibratoCents: number;
  vibratoRate: number;
  volume: number;
  reverb: number;
}

export interface SessionStats {
  durationSeconds: number;
  bowedSeconds: number;
  notesPlayed: number;
  bowDirectionChanges: number;
  stringsUsed: Record<string, number>;
}

export interface SavedSession extends SessionStats {
  savedAt: string;
  exercise: string;
}
