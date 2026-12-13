import { describe, expect, it } from "vitest";
import { detectStickMarkers, emptyStickMarkers } from "./markers";

function paint(rgba: Uint8ClampedArray, width: number, x: number, y: number, size: number, hex: string) {
  const red = Number.parseInt(hex.slice(1, 3), 16);
  const green = Number.parseInt(hex.slice(3, 5), 16);
  const blue = Number.parseInt(hex.slice(5, 7), 16);
  for (let py = y; py < y + size; py += 1) {
    for (let px = x; px < x + size; px += 1) {
      const index = (py * width + px) * 4;
      rgba[index] = red;
      rgba[index + 1] = green;
      rgba[index + 2] = blue;
      rgba[index + 3] = 255;
    }
  }
}

describe("optional stick marker detector", () => {
  it("returns empty markers for invalid or unmarked frames", () => {
    expect(detectStickMarkers(new Uint8ClampedArray(), 0, 0)).toEqual(emptyStickMarkers());
    expect(detectStickMarkers(new Uint8ClampedArray(32), 4, 4)).toEqual(emptyStickMarkers());
    expect(detectStickMarkers(new Uint8ClampedArray(40 * 40 * 4), 40, 40)).toEqual(emptyStickMarkers());
  });

  it("locates four distinct high-contrast marker patches without sending a frame away", () => {
    const width = 100;
    const height = 80;
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let offset = 3; offset < rgba.length; offset += 4) rgba[offset] = 255;
    paint(rgba, width, 8, 8, 16, "#00D9C2");
    paint(rgba, width, 72, 8, 16, "#8D4DFF");
    paint(rgba, width, 8, 56, 16, "#FFB000");
    paint(rgba, width, 72, 56, 16, "#FF3F7A");

    const markers = detectStickMarkers(rgba, width, height, 2);
    expect(markers.nut).not.toBeNull();
    expect(markers.bridge).not.toBeNull();
    expect(markers.bowFrog).not.toBeNull();
    expect(markers.bowTip).not.toBeNull();
    expect(markers.nut!.x).toBeCloseTo(0.16, 1);
    expect(markers.nut!.y).toBeCloseTo(0.2, 1);
    expect(markers.bridge!.x).toBeCloseTo(0.8, 1);
    expect(markers.bowFrog!.y).toBeCloseTo(0.8, 1);
    expect(markers.bowTip!.x).toBeCloseTo(0.8, 1);
    expect(markers.bowTip!.confidence).toBeGreaterThan(0.9);
  });

  it("accepts a printed marker that fills a noticeable part of a low-resolution frame", () => {
    const width = 320;
    const height = 180;
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let offset = 0; offset < rgba.length; offset += 4) {
      rgba[offset] = 36;
      rgba[offset + 1] = 44;
      rgba[offset + 2] = 52;
      rgba[offset + 3] = 255;
    }
    paint(rgba, width, 120, 60, 70, "#00D9C2");

    const markers = detectStickMarkers(rgba, width, height, 2);
    expect(markers.nut).not.toBeNull();
    expect(markers.nut!.confidence).toBeGreaterThan(0.9);
  });

  it("ignores a huge region of marker-like color so a bright background cannot become a stick", () => {
    const width = 100;
    const height = 80;
    const rgba = new Uint8ClampedArray(width * height * 4);
    for (let index = 0; index < rgba.length; index += 4) {
      rgba[index] = 0;
      rgba[index + 1] = 217;
      rgba[index + 2] = 194;
      rgba[index + 3] = 255;
    }
    expect(detectStickMarkers(rgba, width, height, 2).nut).toBeNull();
  });
});
