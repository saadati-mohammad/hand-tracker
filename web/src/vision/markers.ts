import type { MarkerPoint, StickMarkers } from "../types";

export type StickMarkerId = keyof StickMarkers;

const MARKER_IDS: readonly StickMarkerId[] = ["nut", "bridge", "bowFrog", "bowTip"];

export function emptyStickMarkers(): StickMarkers {
  return { nut: null, bridge: null, bowFrog: null, bowTip: null };
}

/**
 * The optional marker-stick mode uses four distinct, high-saturation marker
 * colors. This is intentionally a small on-device detector rather than an
 * upload or a large object-recognition model. The printable sheet documents
 * the same palette for users.
 */
function classifyColor(r: number, g: number, b: number): number {
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const delta = max - min;
  if (max < 105 || delta < 62) return 0;
  const saturation = delta / Math.max(1, max);
  if (saturation < 0.48) return 0;

  let hue = 0;
  if (max === r) hue = 60 * (((g - b) / delta) % 6);
  else if (max === g) hue = 60 * ((b - r) / delta + 2);
  else hue = 60 * ((r - g) / delta + 4);
  if (hue < 0) hue += 360;

  if (hue >= 158 && hue < 190 && g > r * 1.1) return 1; // teal: violin nut
  if (hue >= 248 && hue < 282 && b > r * 1.08) return 2; // violet: violin bridge
  if (hue >= 28 && hue < 54 && r > g * 1.12) return 3; // amber: bow frog
  if ((hue < 14 || hue >= 338) && r > g * 1.25 && b > g * 1.08) return 4; // coral: bow tip
  return 0;
}

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

/** Find the largest connected color patch for each marker in an RGBA image. */
export function detectStickMarkers(
  rgba: Uint8ClampedArray,
  width: number,
  height: number,
  stride = 2,
): StickMarkers {
  const result = emptyStickMarkers();
  if (width < 1 || height < 1 || rgba.length < width * height * 4) return result;
  const sampleStep = Math.max(1, Math.floor(stride));
  const gridWidth = Math.ceil(width / sampleStep);
  const gridHeight = Math.ceil(height / sampleStep);
  const gridSize = gridWidth * gridHeight;
  const mask = new Uint8Array(gridSize);

  for (let gy = 0; gy < gridHeight; gy += 1) {
    const y = Math.min(height - 1, gy * sampleStep);
    for (let gx = 0; gx < gridWidth; gx += 1) {
      const x = Math.min(width - 1, gx * sampleStep);
      const pixel = (y * width + x) * 4;
      mask[gy * gridWidth + gx] = classifyColor(rgba[pixel], rgba[pixel + 1], rgba[pixel + 2]);
    }
  }

  const seen = new Uint8Array(gridSize);
  const queue = new Int32Array(gridSize);
  for (let colorId = 1; colorId <= MARKER_IDS.length; colorId += 1) {
    let bestCount = 0;
    let bestX = 0;
    let bestY = 0;
    for (let index = 0; index < gridSize; index += 1) {
      if (mask[index] !== colorId || seen[index]) continue;
      let head = 0;
      let tail = 0;
      queue[tail++] = index;
      seen[index] = 1;
      let sumX = 0;
      let sumY = 0;
      while (head < tail) {
        const current = queue[head++];
        const gx = current % gridWidth;
        const gy = Math.floor(current / gridWidth);
        sumX += Math.min(width - 0.5, gx * sampleStep + sampleStep / 2);
        sumY += Math.min(height - 0.5, gy * sampleStep + sampleStep / 2);
        for (let dy = -1; dy <= 1; dy += 1) {
          for (let dx = -1; dx <= 1; dx += 1) {
            if (!dx && !dy) continue;
            const nx = gx + dx;
            const ny = gy + dy;
            if (nx < 0 || ny < 0 || nx >= gridWidth || ny >= gridHeight) continue;
            const neighbor = ny * gridWidth + nx;
            if (!seen[neighbor] && mask[neighbor] === colorId) {
              seen[neighbor] = 1;
              queue[tail++] = neighbor;
            }
          }
        }
      }
      if (tail > bestCount) {
        bestCount = tail;
        bestX = sumX / tail;
        bestY = sumY / tail;
      }
    }
    // The printed stickers can fill a noticeable part of the camera preview at
    // close range. Keep rejecting broad color backgrounds, but allow markers up
    // to 12% of the sampled frame so they remain detectable during calibration.
    const maxPatch = Math.max(80, gridSize * 0.12);
    if (bestCount >= 3 && bestCount <= maxPatch) {
      const marker: MarkerPoint = {
        x: clamp01(bestX / width),
        y: clamp01(bestY / height),
        confidence: clamp01(bestCount / 18),
      };
      result[MARKER_IDS[colorId - 1]] = marker;
    }
  }
  return result;
}
