import type { CalibrationProfile, Handedness, Language, SavedSession, StudioSettings } from "./types";

export const SETTINGS_KEY = "air-violin.web.settings.v1";
export const CALIBRATION_KEY = "air-violin.web.calibration.v1";
export const SESSIONS_KEY = "air-violin.web.sessions.v1";
export const CONSENT_KEY = "air-violin.web.privacy.v1";
export const LANGUAGE_KEY = "air-violin.web.language.v1";

export const DEFAULT_SETTINGS: StudioSettings = {
  mirror: true,
  handedness: "right",
  cameraFacing: "user",
  volume: 0.68,
  reverb: 0.2,
  tuningCents: 0,
  tuningPreset: "standard",
  sensitivity: 0.58,
  poseAssist: false,
  showLandmarks: true,
  touchHints: true,
  trackingMode: "hands",
  tonePreset: "concert",
};

export function emptyCalibration(handedness: Handedness = "right"): CalibrationProfile {
  return {
    instrumentNut: null,
    instrumentBridge: null,
    bowStart: null,
    bowEnd: null,
    handedness,
    updatedAt: null,
  };
}

function readJSON<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function clamp(value: unknown, min: number, max: number, fallback: number): number {
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) ? Math.min(max, Math.max(min, number)) : fallback;
}

export function loadSettings(): StudioSettings {
  const raw = readJSON<Partial<StudioSettings> & { stickAssist?: boolean }>(SETTINGS_KEY, {});
  const candidate = { ...DEFAULT_SETTINGS, ...raw };
  return {
    mirror: Boolean(candidate.mirror),
    handedness: candidate.handedness === "left" ? "left" : "right",
    cameraFacing: candidate.cameraFacing === "environment" ? "environment" : "user",
    volume: clamp(candidate.volume, 0, 1, DEFAULT_SETTINGS.volume),
    reverb: clamp(candidate.reverb, 0, 0.8, DEFAULT_SETTINGS.reverb),
    tuningCents: clamp(candidate.tuningCents, -100, 100, 0),
    tuningPreset: ["standard", "down", "eb-flat"].includes(candidate.tuningPreset ?? "")
      ? candidate.tuningPreset!
      : "standard",
    sensitivity: clamp(candidate.sensitivity, 0, 1, DEFAULT_SETTINGS.sensitivity),
    poseAssist: Boolean(candidate.poseAssist),
    showLandmarks: Boolean(candidate.showLandmarks),
    touchHints: Boolean(candidate.touchHints),
    trackingMode: ["hands", "sticks", "hybrid"].includes(raw.trackingMode ?? "")
      ? raw.trackingMode!
      : raw.stickAssist ? "hybrid" : "hands",
    tonePreset: ["concert", "warm", "bright", "folk"].includes(candidate.tonePreset ?? "")
      ? candidate.tonePreset!
      : "concert",
  };
}

export function saveSettings(settings: StudioSettings): void {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
}

export function loadCalibration(handedness: Handedness): CalibrationProfile {
  const raw = readJSON<Partial<CalibrationProfile>>(CALIBRATION_KEY, {});
  const parsePoint = (value: unknown): [number, number] | null => {
    if (!Array.isArray(value) || value.length !== 2) return null;
    const [x, y] = value.map(Number);
    if (!Number.isFinite(x) || !Number.isFinite(y) || x < -0.25 || x > 1.25 || y < -0.25 || y > 1.25) {
      return null;
    }
    return [x, y];
  };
  const savedHandedness = raw.handedness === "left" ? "left" : "right";
  if (savedHandedness !== handedness) return emptyCalibration(handedness);
  const updatedAt = Number(raw.updatedAt);
  return {
    instrumentNut: parsePoint(raw.instrumentNut),
    instrumentBridge: parsePoint(raw.instrumentBridge),
    bowStart: parsePoint(raw.bowStart),
    bowEnd: parsePoint(raw.bowEnd),
    handedness,
    updatedAt: Number.isFinite(updatedAt) ? updatedAt : null,
  };
}

export function saveCalibration(profile: CalibrationProfile): void {
  localStorage.setItem(CALIBRATION_KEY, JSON.stringify(profile));
}

function isSavedSession(value: unknown): value is SavedSession {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const session = value as Partial<SavedSession>;
  const stats = [session.durationSeconds, session.bowedSeconds, session.notesPlayed, session.bowDirectionChanges];
  const strings = session.stringsUsed;
  return typeof session.savedAt === "string"
    && Number.isFinite(Date.parse(session.savedAt))
    && typeof session.exercise === "string"
    && stats.every((stat) => typeof stat === "number" && Number.isFinite(stat) && stat >= 0)
    && Boolean(strings && typeof strings === "object" && !Array.isArray(strings)
      && ["G", "D", "A", "E"].every((name) => typeof strings[name] === "number" && Number.isFinite(strings[name]) && strings[name] >= 0))
    && (session.recording === undefined || (Array.isArray(session.recording) && session.recording.length <= 2000
      && session.recording.every((note) => Boolean(note && typeof note === "object"
        && Number.isFinite(note.midi) && note.midi >= 24 && note.midi <= 108
        && Number.isFinite(note.startedAt) && note.startedAt >= 0
        && Number.isFinite(note.durationMs) && note.durationMs >= 0 && note.durationMs <= 120_000
        && ["G", "D", "A", "E"].includes(note.stringName)
        && (note.movement === undefined || (Array.isArray(note.movement) && note.movement.length <= 600
          && note.movement.every((frame) => Boolean(frame && Number.isFinite(frame.atMs) && frame.atMs >= 0 && frame.atMs <= 120_000
            && [-1, 0, 1].includes(frame.direction) && Number.isFinite(frame.speed) && frame.speed >= 0 && frame.speed <= 1
            && Number.isFinite(frame.pressure) && frame.pressure >= 0 && frame.pressure <= 1))))))));
}

export function loadSessions(): SavedSession[] {
  const rows = readJSON<unknown>(SESSIONS_KEY, []);
  if (!Array.isArray(rows)) return [];
  return rows.filter(isSavedSession).slice(-20).reverse();
}

export function saveSession(session: SavedSession): SavedSession[] {
  const rows = readJSON<unknown>(SESSIONS_KEY, []);
  const validRows = Array.isArray(rows) ? rows.filter(isSavedSession) : [];
  const next = [...validRows, session].slice(-20);
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(next));
  return next.reverse();
}

export function loadLanguage(): Language {
  const value = readJSON<unknown>(LANGUAGE_KEY, "fa");
  return value === "en" || value === "es" || value === "fr" || value === "ar" || value === "fa" ? value : "fa";
}

export function saveLanguage(language: Language): void {
  localStorage.setItem(LANGUAGE_KEY, JSON.stringify(language));
}

export function clearStudioData(): void {
  localStorage.removeItem(CONSENT_KEY);
  localStorage.removeItem(SETTINGS_KEY);
  localStorage.removeItem(CALIBRATION_KEY);
  localStorage.removeItem(SESSIONS_KEY);
  // Retain the UI language so a data reset does not switch the user's interface unexpectedly.
}
