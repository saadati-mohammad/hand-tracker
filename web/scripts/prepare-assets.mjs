import { copyFile, mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const repoRoot = resolve(fileURLToPath(new URL("../..", import.meta.url)));
const publicRoot = resolve(repoRoot, "web/public");
const packageRoot = dirname(require.resolve("@mediapipe/tasks-vision"));
const wasmSource = join(packageRoot, "wasm");
const wasmVersion = "1.4.0";
const wasmTarget = join(publicRoot, "wasm", `tasks-vision-${wasmVersion}`);
const modelTarget = join(publicRoot, "models");

await Promise.all([mkdir(wasmTarget, { recursive: true }), mkdir(modelTarget, { recursive: true })]);

for (const file of ["vision_wasm_internal.js", "vision_wasm_internal.wasm"]) {
  await copyFile(join(wasmSource, file), join(wasmTarget, file));
}

for (const file of ["hand_landmarker.task", "pose_landmarker_lite.task"]) {
  await copyFile(join(repoRoot, "assets", file), join(modelTarget, file));
}

console.log(`Prepared MediaPipe ${wasmVersion} WASM and the repository's hand/pose models.`);
