import type { DetectedHand, Landmark, PoseWrists } from "../types";

export type WorkerInput =
  | { type: "init"; wasmBase: string; handModel: string; poseModel: string; poseAssist: boolean }
  | { type: "frame"; bitmap: ImageBitmap; timestamp: number }
  | { type: "pose"; enabled: boolean }
  | { type: "close" };

export type WorkerOutput =
  | { type: "ready"; poseAssist: boolean; backend: "CPU" }
  | { type: "frame"; timestamp: number; hands: DetectedHand[]; pose: PoseWrists | null; fps: number }
  | { type: "pose-state"; enabled: boolean }
  | { type: "error"; message: string; scope: "init" | "pose" | "frame" };

export interface RawLandmark extends Landmark {}
