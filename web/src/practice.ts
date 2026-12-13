import { roundTiesToEven } from "./rounding";

export interface Exercise {
  key: string;
  titleKey: "freePlay" | "openStrings" | "gMajor" | "dMajor" | "aMinor" | "chromatic" | "songOde" | "songTwinkle" | "songFrere" | "songGreensleeves" | "songMary";
  descriptionKey: "exerciseFreeDescription" | "exerciseOpenDescription" | "exerciseScaleDescription" | "exerciseChromaticDescription" | "exerciseSongDescription";
  midiNotes: readonly number[];
}

export const EXERCISES: readonly Exercise[] = [
  { key: "free", titleKey: "freePlay", descriptionKey: "exerciseFreeDescription", midiNotes: [] },
  { key: "open", titleKey: "openStrings", descriptionKey: "exerciseOpenDescription", midiNotes: [55, 62, 69, 76] },
  { key: "g-major", titleKey: "gMajor", descriptionKey: "exerciseScaleDescription", midiNotes: [55, 57, 59, 60, 62, 64, 66, 67, 69] },
  { key: "d-major", titleKey: "dMajor", descriptionKey: "exerciseScaleDescription", midiNotes: [62, 64, 66, 67, 69, 71, 73, 74, 76] },
  { key: "a-minor", titleKey: "aMinor", descriptionKey: "exerciseScaleDescription", midiNotes: [57, 59, 60, 62, 64, 65, 67, 69] },
  { key: "chromatic", titleKey: "chromatic", descriptionKey: "exerciseChromaticDescription", midiNotes: Array.from({ length: 13 }, (_, i) => 55 + i) },
  { key: "song:ode", titleKey: "songOde", descriptionKey: "exerciseSongDescription", midiNotes: [64, 64, 65, 67, 67, 65, 64, 62, 60, 60, 62, 64, 64, 62, 62, 64, 64, 65, 67, 67, 65, 64, 62, 60, 60, 62, 64, 62, 60, 60] },
  { key: "song:twinkle", titleKey: "songTwinkle", descriptionKey: "exerciseSongDescription", midiNotes: [60, 60, 67, 67, 69, 69, 67, 65, 65, 64, 64, 62, 62, 60, 67, 67, 65, 65, 64, 64, 62, 67, 67, 65, 65, 64, 64, 62, 60, 60, 67, 67, 69, 69, 67] },
  { key: "song:frere", titleKey: "songFrere", descriptionKey: "exerciseSongDescription", midiNotes: [60, 62, 64, 60, 60, 62, 64, 60, 64, 65, 67, 64, 65, 67] },
  { key: "song:greensleeves", titleKey: "songGreensleeves", descriptionKey: "exerciseSongDescription", midiNotes: [64, 67, 69, 71, 72, 71, 69, 66, 62, 62, 64, 66, 67, 66, 64, 64, 64, 69, 71, 72, 71, 69, 66, 62] },
  { key: "song:mary", titleKey: "songMary", descriptionKey: "exerciseSongDescription", midiNotes: [64, 62, 60, 62, 64, 64, 64, 62, 62, 62, 64, 67, 67, 64, 62, 60, 62, 64, 64, 64, 64, 62, 62, 64, 62, 60] },
];

export interface PracticeProgress {
  exercise: Exercise;
  targetIndex: number;
  hits: number;
  attempts: number;
  bestCentsError: number | null;
  bpm: number;
  metronome: boolean;
  repeatStart: number | null;
  repeatEnd: number | null;
}

export function createPracticeProgress(): PracticeProgress {
  return { exercise: EXERCISES[0], targetIndex: 0, hits: 0, attempts: 0, bestCentsError: null, bpm: 72, metronome: false, repeatStart: null, repeatEnd: null };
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
    const nextTarget = progress.targetIndex + 1;
    const hasValidLoop = progress.repeatStart !== null && progress.repeatEnd !== null
      && progress.repeatStart >= 0 && progress.repeatEnd > progress.repeatStart
      && progress.repeatEnd <= progress.exercise.midiNotes.length;
    progress.targetIndex = hasValidLoop && (nextTarget >= progress.repeatEnd! || nextTarget < progress.repeatStart!)
      ? progress.repeatStart!
      : nextTarget % progress.exercise.midiNotes.length;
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
