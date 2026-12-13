/// <reference lib="webworker" />
import { FilesetResolver, HandLandmarker, PoseLandmarker } from "@mediapipe/tasks-vision";
import type { WorkerInput, WorkerOutput } from "./protocol";

let handsTask: HandLandmarker | null = null;
let poseTask: PoseLandmarker | null = null;
let visionFiles: Awaited<ReturnType<typeof FilesetResolver.forVisionTasks>> | null = null;
let poseModelPath = "";
let visionBusy = false;
let lastFrameTime: number | null = null;
let smoothedFps = 0;
let lastFrameError = "";

const send = (message: WorkerOutput) => self.postMessage(message);

async function loadPose(enabled: boolean): Promise<void> {
  if (enabled && !poseTask) {
    if (!visionFiles) throw new Error("Vision runtime is not ready.");
    poseTask = await PoseLandmarker.createFromOptions(visionFiles, {
      baseOptions: { modelAssetPath: poseModelPath, delegate: "CPU" },
      runningMode: "VIDEO",
      numPoses: 1,
      minPoseDetectionConfidence: 0.5,
      minPosePresenceConfidence: 0.5,
      minTrackingConfidence: 0.5,
    });
  } else if (!enabled && poseTask) {
    poseTask.close();
    poseTask = null;
  }
  send({ type: "pose-state", enabled: Boolean(poseTask) });
}

async function initialize(message: Extract<WorkerInput, { type: "init" }>): Promise<void> {
  try {
    visionFiles = await FilesetResolver.forVisionTasks(message.wasmBase, false);
    poseModelPath = message.poseModel;
    handsTask = await HandLandmarker.createFromOptions(visionFiles, {
      baseOptions: { modelAssetPath: message.handModel, delegate: "CPU" },
      runningMode: "VIDEO",
      numHands: 2,
      minHandDetectionConfidence: 0.6,
      minHandPresenceConfidence: 0.6,
      minTrackingConfidence: 0.6,
    });
    if (message.poseAssist) await loadPose(true);
    send({ type: "ready", poseAssist: Boolean(poseTask), backend: "CPU" });
  } catch (error) {
    send({ type: "error", scope: "init", message: error instanceof Error ? error.message : String(error) });
  }
}

function copyLandmarks(points: Array<{ x: number; y: number; z?: number; visibility?: number; presence?: number }>) {
  return points.map(({ x, y, z, visibility, presence }) => ({ x, y, z, visibility, presence }));
}

function processFrame(message: Extract<WorkerInput, { type: "frame" }>): void {
  const { bitmap, timestamp } = message;
  if (!handsTask || visionBusy) {
    bitmap.close();
    return;
  }
  visionBusy = true;
  try {
    const result = handsTask.detectForVideo(bitmap, timestamp);
    const hands = result.landmarks.map((landmarks, index) => ({
      landmarks: copyLandmarks(landmarks),
      handedness: result.handednesses[index]?.[0]?.categoryName ?? "",
      score: result.handednesses[index]?.[0]?.score ?? 0,
    }));
    let pose = null;
    if (poseTask) {
      const poseResult = poseTask.detectForVideo(bitmap, timestamp);
      const landmarks = poseResult.landmarks[0];
      if (landmarks?.length >= 17) {
        pose = {
          left: copyLandmarks([landmarks[15]])[0],
          right: copyLandmarks([landmarks[16]])[0],
        };
      }
    }
    const delta = lastFrameTime === null ? 0 : timestamp - lastFrameTime;
    if (delta > 0) {
      const instant = 1000 / delta;
      smoothedFps = smoothedFps <= 0 ? instant : 0.86 * smoothedFps + 0.14 * instant;
    }
    lastFrameTime = timestamp;
    lastFrameError = "";
    send({ type: "frame", timestamp, hands, pose, fps: smoothedFps });
  } catch (error) {
    const messageText = error instanceof Error ? error.message : String(error);
    if (messageText !== lastFrameError) send({ type: "error", scope: "frame", message: messageText });
    lastFrameError = messageText;
  } finally {
    bitmap.close();
    visionBusy = false;
  }
}

self.onmessage = (event: MessageEvent<WorkerInput>) => {
  const message = event.data;
  if (message.type === "init") {
    void initialize(message);
  } else if (message.type === "frame") {
    processFrame(message);
  } else if (message.type === "pose") {
    void loadPose(message.enabled).catch((error: unknown) => {
      send({ type: "error", scope: "pose", message: error instanceof Error ? error.message : String(error) });
    });
  } else if (message.type === "close") {
    handsTask?.close();
    poseTask?.close();
    handsTask = null;
    poseTask = null;
    self.close();
  }
};
