import { roundTiesToEven } from "./rounding";

export interface Exercise {
  key: string;
  titleKey: "freePlay" | "openStrings" | "gMajor" | "dMajor" | "aMinor" | "chromatic";
  descriptionKey: "exerciseFreeDescription" | "exerciseOpenDescription" | "exerciseScaleDescription" | "exerciseChromaticDescription";
  midiNotes: readonly number[];
}

export const EXERCISES: readonly Exercise[] = [
  { key: "free", titleKey: "freePlay", descriptionKey: "exerciseFreeDescription", midiNotes: [] },
  { key: "open", titleKey: "openStrings", descriptionKey: "exerciseOpenDescription", midiNotes: [55, 62, 69, 76] },
  { key: "g-major", titleKey: "gMajor", descriptionKey: "exerciseScaleDescription", midiNotes: [55, 57, 59, 60, 62, 64, 66, 67, 69] },
  { key: "d-major", titleKey: "dMajor", descriptionKey: "exerciseScaleDescription", midiNotes: [62, 64, 66, 67, 69, 71, 73, 74, 76] },
  { key: "a-minor", titleKey: "aMinor", descriptionKey: "exerciseScaleDescription", midiNotes: [57, 59, 60, 62, 64, 65, 67, 69] },
  { key: "chromatic", titleKey: "chromatic", descriptionKey: "exerciseChromaticDescription", midiNotes: Array.from({ length: 13 }, (_, i) => 55 + i) },
];

export interface PracticeProgress {
  exercise: Exercise;
  targetIndex: number;
  hits: number;
  attempts: number;
  bestCentsError: number | null;
  bpm: number;
  metronome: boolean;
}

export function createPracticeProgress(): PracticeProgress {
  return { exercise: EXERCISES[0], targetIndex: 0, hits: 0, attempts: 0, bestCentsError: null, bpm: 72, metronome: false };
}

export const PRACTICE_OBSERVATION_INTERVAL_MS = 350;

export function practiceObservationDelay(nowMs: number, lastObservationAt: number): number {
  return Math.max(0, PRACTICE_OBSERVATION_INTERVAL_MS - (nowMs - lastObservationAt));
}

export function practiceTarget(progress: PracticeProgress): number | null {
  const { midiNotes } = progress.exercise;
  return midiNotes.length ? midiNotes[progress.targetIndex % midiNotes.length] : null;
}

export function practiceObserve(progress: PracticeProgress, midi: number | null, active: boolean): boolean | null {
  if (!active || midi === null) return null;
  const target = practiceTarget(progress);
  if (target === null) return null;
  const error = Math.abs(midi - target) * 100;
  progress.attempts += 1;
  progress.bestCentsError = progress.bestCentsError === null ? error : Math.min(error, progress.bestCentsError);
  const hit = error <= 55;
  if (hit) {
    progress.hits += 1;
    progress.targetIndex = (progress.targetIndex + 1) % progress.exercise.midiNotes.length;
  }
  return hit;
}

export function midiToHz(midi: number): number {
  return 440 * 2 ** ((midi - 69) / 12);
}

export function midiName(midi: number): string {
  const names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const rounded = roundTiesToEven(midi);
  return `${names[((rounded % 12) + 12) % 12]}${Math.floor(rounded / 12) - 1}`;
}

export function noteCentsError(midi: number, target: number): number {
  return Math.abs(midi - target) * 100;
}
