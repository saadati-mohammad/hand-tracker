/// <reference lib="webworker" />
import { FilesetResolver, HandLandmarker, PoseLandmarker } from "@mediapipe/tasks-vision";
import { detectStickMarkers, emptyStickMarkers } from "./markers";
import type { WorkerInput, WorkerOutput } from "./protocol";

let handsTask: HandLandmarker | null = null;
let poseTask: PoseLandmarker | null = null;
let visionFiles: Awaited<ReturnType<typeof FilesetResolver.forVisionTasks>> | null = null;
let wasmModuleInstance = 0;
let poseModelPath = "";
let stickAssist = false;
let markerCanvas: OffscreenCanvas | null = null;

function detectFrameMarkers(bitmap: ImageBitmap) {
  if (!stickAssist || typeof OffscreenCanvas === "undefined") return emptyStickMarkers();
  try {
    if (!markerCanvas || markerCanvas.width !== bitmap.width || markerCanvas.height !== bitmap.height) {
      markerCanvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    }
    const context = markerCanvas.getContext("2d", { willReadFrequently: true });
    if (!context) return emptyStickMarkers();
    context.drawImage(bitmap, 0, 0);
    const pixels = context.getImageData(0, 0, bitmap.width, bitmap.height);
    return detectStickMarkers(pixels.data, bitmap.width, bitmap.height, 2);
  } catch {
    // Marker recognition is optional; hands and pose continue if canvas pixels
    // are unavailable in a browser worker.
    return emptyStickMarkers();
  }
}

function createTaskFileset() {
  if (!visionFiles) throw new Error("Vision runtime is not ready.");
  // MediaPipe clears self.ModuleFactory after each task initializes. Module
  // workers dynamically import this ESM loader, so a repeated import of the
  // same URL is served from the module cache and cannot restore that global.
  // A unique query makes each task initialization evaluate the loader again.
  return {
    ...visionFiles,
    wasmLoaderPath: `${visionFiles.wasmLoaderPath}?module-instance=${++wasmModuleInstance}`,
  };
}
let visionBusy = false;
let lastFrameTime: number | null = null;
let smoothedFps = 0;
let lastFrameError = "";

// MediaPipe Tasks Vision sends aggregate performance logs to Google's ODML
// endpoint when a task is closed. The studio keeps vision processing private
// and local, so silently acknowledge that optional telemetry instead of
// sending any data off-device. Model/WASM requests to this app still use fetch.
const nativeFetch = self.fetch.bind(self);
self.fetch = (input, init) => {
  const inputUrl = input instanceof Request ? input.url : input instanceof URL ? input.href : input;
  const requestUrl = new URL(inputUrl, self.location.href);
  if (requestUrl.origin === "https://odml.pa.googleapis.com" && requestUrl.pathname === "/v1/log") {
    return Promise.resolve(new Response(null, { status: 204 }));
  }
  return nativeFetch(input, init);
};

const send = (message: WorkerOutput) => self.postMessage(message);

async function loadPose(enabled: boolean): Promise<void> {
  if (enabled && !poseTask) {
    if (!visionFiles) throw new Error("Vision runtime is not ready.");
    poseTask = await PoseLandmarker.createFromOptions(createTaskFileset(), {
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
    // This worker is an ES module, so use MediaPipe's module-compatible loader.
    // The legacy loader is loaded through dynamic import in module workers and
    // does not expose ModuleFactory on the worker global, causing initialization
    // to fail with "ModuleFactory not set".
    visionFiles = await FilesetResolver.forVisionTasks(message.wasmBase, true);
    poseModelPath = message.poseModel;
    stickAssist = message.stickAssist;
    handsTask = await HandLandmarker.createFromOptions(createTaskFileset(), {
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
    const markers = detectFrameMarkers(bitmap);
    const delta = lastFrameTime === null ? 0 : timestamp - lastFrameTime;
    if (delta > 0) {
      const instant = 1000 / delta;
      smoothedFps = smoothedFps <= 0 ? instant : 0.86 * smoothedFps + 0.14 * instant;
    }
    lastFrameTime = timestamp;
    lastFrameError = "";
    send({ type: "frame", timestamp, hands, pose, markers, fps: smoothedFps });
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
  } else if (message.type === "markers") {
    stickAssist = message.enabled;
  } else if (message.type === "close") {
    handsTask?.close();
    poseTask?.close();
    handsTask = null;
    poseTask = null;
    self.close();
  }
};
