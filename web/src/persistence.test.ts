import { afterEach, describe, expect, it, vi } from "vitest";
import { CALIBRATION_KEY, CONSENT_KEY, LANGUAGE_KEY, SESSIONS_KEY, SETTINGS_KEY, clearStudioData, loadSettings, loadSessions, saveSession } from "./persistence";
import type { SavedSession } from "./types";

function fakeStorage() {
  const values = new Map<string, string>();
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
    clear: () => values.clear(),
    key: (index: number) => [...values.keys()][index] ?? null,
    get length() { return values.size; },
  };
}

afterEach(() => vi.unstubAllGlobals());

describe("saved studio preferences", () => {
  it("migrates the previous marker-assist flag into hybrid tracking", () => {
    const storage = fakeStorage();
    vi.stubGlobal("localStorage", storage);
    storage.setItem(SETTINGS_KEY, JSON.stringify({ stickAssist: true, tonePreset: "warm" }));
    expect(loadSettings().trackingMode).toBe("hybrid");
    expect(loadSettings().tonePreset).toBe("warm");
    storage.setItem(SETTINGS_KEY, JSON.stringify({ trackingMode: "sticks" }));
    expect(loadSettings().trackingMode).toBe("sticks");
  });
});

describe("local session history", () => {
  it("clears studio data but retains the chosen interface language", () => {
    const storage = fakeStorage();
    vi.stubGlobal("localStorage", storage);
    for (const key of [CONSENT_KEY, SETTINGS_KEY, CALIBRATION_KEY, SESSIONS_KEY, LANGUAGE_KEY]) {
      storage.setItem(key, '"en"');
    }

    clearStudioData();

    expect(storage.getItem(CONSENT_KEY)).toBeNull();
    expect(storage.getItem(SETTINGS_KEY)).toBeNull();
    expect(storage.getItem(CALIBRATION_KEY)).toBeNull();
    expect(storage.getItem(SESSIONS_KEY)).toBeNull();
    expect(storage.getItem(LANGUAGE_KEY)).toBe('"en"');
  });

  it("keeps only valid sessions and returns newest first", () => {
    const storage = fakeStorage();
    vi.stubGlobal("localStorage", storage);
    const older: SavedSession = {
      durationSeconds: 14,
      bowedSeconds: 8.4,
      notesPlayed: 5,
      bowDirectionChanges: 3,
      stringsUsed: { G: 1, D: 2, A: 2, E: 0 },
      savedAt: "2026-12-12T12:00:00.000Z",
      exercise: "g-major",
    };
    const newer = { ...older, savedAt: "2026-12-13T12:00:00.000Z", exercise: "open" };
    saveSession(older);
    saveSession(newer);
    storage.setItem("air-violin.web.sessions.v1", JSON.stringify([older, { savedAt: "invalid" }, newer]));
    expect(loadSessions()).toEqual([newer, older]);
  });

  it("stores optional note and bow-motion recordings only when their bounded data is valid", () => {
    const storage = fakeStorage();
    vi.stubGlobal("localStorage", storage);
    const base: SavedSession = {
      durationSeconds: 5,
      bowedSeconds: 3,
      notesPlayed: 1,
      bowDirectionChanges: 1,
      stringsUsed: { G: 0, D: 0, A: 1, E: 0 },
      savedAt: "2026-12-13T12:00:00.000Z",
      exercise: "free",
      recording: [{
        midi: 69,
        startedAt: 0,
        durationMs: 1800,
        stringName: "A",
        movement: [{ atMs: 0, direction: 1, speed: 0.55, pressure: 0.5 }],
      }],
    };
    saveSession(base);
    expect(loadSessions()[0].recording?.[0].movement?.[0].direction).toBe(1);
    storage.setItem(SESSIONS_KEY, JSON.stringify([{ ...base, recording: [{ ...base.recording![0], movement: [{ atMs: 4, direction: 2, speed: 2, pressure: 0.5 }] }] }]));
    expect(loadSessions()).toEqual([]);
  });

  it("caps persisted history at twenty entries", () => {
    vi.stubGlobal("localStorage", fakeStorage());
    for (let index = 0; index < 22; index += 1) {
      saveSession({
        durationSeconds: index + 1,
        bowedSeconds: 1,
        notesPlayed: 1,
        bowDirectionChanges: 0,
        stringsUsed: { G: 1, D: 0, A: 0, E: 0 },
        savedAt: new Date(Date.UTC(2026, 0, index + 1)).toISOString(),
        exercise: "free",
      });
    }
    expect(loadSessions()).toHaveLength(20);
    expect(loadSessions()[0].durationSeconds).toBe(22);
    expect(loadSessions().at(-1)?.durationSeconds).toBe(3);
  });
});
