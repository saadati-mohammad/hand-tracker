import { useCallback, useEffect, useRef, useState } from "react";
import type { AudioControl, BowMovement, CalibrationAnchor, CalibrationProfile, CameraFacing, DetectedHand, FingerNote, MarkerPoint, PerformanceState, RecordedNote, SavedSession, SessionStats, StickMarkers, StudioSettings, VisionSnapshot } from "../types";
import { BowMotionTracker, calibrationComplete, captureAnchor, emptyBowMovement, emptyPerformanceState, FingerboardInterpreter, handForSide, MusicController, bowHandSide, violinHandSide, TUNINGS, touchMidi } from "./geometry";
import { midiName, midiToHz } from "../practice";
import { BowedStringAudio } from "./audio";
import { DEFAULT_SETTINGS, emptyCalibration, clearStudioData, loadCalibration, loadSessions, loadSettings, saveCalibration, saveSession, saveSettings } from "../persistence";
import type { WorkerInput, WorkerOutput } from "../vision/protocol";
import { emptyStickMarkers } from "../vision/markers";
import type { JamPerformancePacket } from "./jam";

export type CameraStatus = "idle" | "requesting" | "loading" | "ready" | "error";
export type CameraError = "unsupported" | "secure" | "permission" | "busy" | "vision" | "unknown";
export type StudioMode = "air" | "touch";

const INITIAL_VISION: VisionSnapshot = { hands: [], pose: null, markers: emptyStickMarkers(), fps: 0, timestamp: 0 };
const INITIAL_CONTROL: AudioControl = {
  frequency: 440,
  secondaryFrequency: 0,
  active: false,
  bowSpeed: 0,
  pressureProxy: 0.45,
  vibratoCents: 0,
  vibratoRate: 5,
  volume: 0.68,
  reverb: 0.2,
};

function safeWrite<T>(write: () => T): T | undefined {
  try {
    return write();
  } catch {
    return undefined;
  }
}

function bowMarkerCenter(markers: StickMarkers): MarkerPoint | null {
  if (!markers.bowFrog || !markers.bowTip) return null;
  return {
    x: (markers.bowFrog.x + markers.bowTip.x) / 2,
    y: (markers.bowFrog.y + markers.bowTip.y) / 2,
    confidence: Math.min(markers.bowFrog.confidence, markers.bowTip.confidence),
  };
}

function classifyCameraError(error: unknown): CameraError {
  if (!window.isSecureContext && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") return "secure";
  if (!navigator.mediaDevices?.getUserMedia) return "unsupported";
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError" || name === "PermissionDeniedError") return "permission";
  if (name === "NotReadableError" || name === "AbortError" || name === "TrackStartError") return "busy";
  return "unknown";
}

function makeTouchNote(stringIndex: number, midi: number) {
  const stringName = ["G", "D", "A", "E"][stringIndex] ?? "G";
  return {
    midi,
    frequency: midiToHz(midi),
    noteName: midiName(midi),
    stringIndex,
    stringName,
    finger: "touch",
    confidence: 1,
    vibratoCents: 0,
    vibratoRate: 5,
    secondaryMidi: null,
  };
}

export function useStudio(sendJam?: (packet: JamPerformancePacket) => void) {
  const [settings, setSettings] = useState<StudioSettings>(() => loadSettings());
  const settingsRef = useRef(settings);
  settingsRef.current = settings;

  const [calibration, setCalibration] = useState<CalibrationProfile>(() => loadCalibration(settings.handedness));
  const calibrationRef = useRef(calibration);
  calibrationRef.current = calibration;

  const [cameraStatus, setCameraStatus] = useState<CameraStatus>("idle");
  const [cameraError, setCameraError] = useState<CameraError | null>(null);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [vision, setVision] = useState<VisionSnapshot>(INITIAL_VISION);
  const visionRef = useRef<VisionSnapshot>(INITIAL_VISION);
  const [performanceState, setPerformanceState] = useState<PerformanceState>(() => emptyPerformanceState());
  const [sessionStats, setSessionStats] = useState<SessionStats>(() => ({ durationSeconds: 0, bowedSeconds: 0, notesPlayed: 0, bowDirectionChanges: 0, stringsUsed: { G: 0, D: 0, A: 0, E: 0 } }));
  const [sessions, setSessions] = useState<SavedSession[]>(() => loadSessions());
  const [recordingEnabled, setRecordingEnabled] = useState(false);
  const [recording, setRecording] = useState<RecordedNote[]>([]);
  const [isReplaying, setIsReplaying] = useState(false);
  const [mode, setMode] = useState<StudioMode>("air");
  const [muted, setMuted] = useState(false);
  const mutedRef = useRef(false);
  mutedRef.current = muted;
  const [audioReady, setAudioReady] = useState(false);
  const [audioError, setAudioError] = useState(false);
  const [poseLoading, setPoseLoading] = useState(false);
  const [poseEnabled, setPoseEnabled] = useState(false);
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);

  const audioRef = useRef<BowedStringAudio | null>(null);
  const audioControlRef = useRef<AudioControl>({ ...INITIAL_CONTROL });
  const fingerboardRef = useRef(new FingerboardInterpreter());
  const bowTrackerRef = useRef(new BowMotionTracker());
  const musicRef = useRef(new MusicController());
  const workerRef = useRef<Worker | null>(null);
  const animationRef = useRef<number | null>(null);
  const frameBusyRef = useRef(false);
  const captureBusyRef = useRef(false);
  const lastTimestampRef = useRef(0);
  const lastUiUpdateRef = useRef(0);
  const lastStatsUpdateRef = useRef(0);
  const lastSavedRef = useRef(false);
  const handsRef = useRef<DetectedHand[]>([]);
  const cameraRequestRef = useRef(0);
  const skipNextSettingsPersistRef = useRef(false);
  const recordingEnabledRef = useRef(false);
  const recordedNotesRef = useRef<RecordedNote[]>([]);
  const activeRecordedNoteRef = useRef<RecordedNote | null>(null);
  const recordingStartedAtRef = useRef<number | null>(null);
  const lastMovementSampleAtRef = useRef(0);
  const lastRecordingUiUpdateRef = useRef(0);
  const isReplayingRef = useRef(false);
  const replayTimersRef = useRef<number[]>([]);

  const finishCurrentRecording = useCallback((elapsedMs: number) => {
    const active = activeRecordedNoteRef.current;
    if (!active) return;
    const durationMs = Math.max(active.durationMs, Math.min(120_000, elapsedMs - active.startedAt));
    recordedNotesRef.current = [...recordedNotesRef.current, { ...active, durationMs }].slice(-2000);
    activeRecordedNoteRef.current = null;
    setRecording([...recordedNotesRef.current]);
  }, []);

  const recordPerformanceFrame = useCallback((note: FingerNote | null, bow: BowMovement, timestamp: number) => {
    if (!recordingEnabledRef.current) return;
    const startedAt = recordingStartedAtRef.current ?? timestamp;
    recordingStartedAtRef.current = startedAt;
    const elapsedMs = Math.max(0, timestamp - startedAt);
    if (!note || !bow.active || bow.speed <= 0) {
      finishCurrentRecording(elapsedMs);
      return;
    }
    const active = activeRecordedNoteRef.current;
    const noteKey = `${Math.round(note.midi)}:${note.stringName}`;
    const activeKey = active ? `${Math.round(active.midi)}:${active.stringName}` : "";
    if (!active || activeKey !== noteKey) {
      finishCurrentRecording(elapsedMs);
      activeRecordedNoteRef.current = {
        midi: note.midi,
        startedAt: Math.min(120_000, elapsedMs),
        durationMs: 0,
        stringName: note.stringName,
        movement: [],
      };
      lastMovementSampleAtRef.current = timestamp - 100;
    }
    const current = activeRecordedNoteRef.current!;
    current.durationMs = Math.max(0, Math.min(120_000, elapsedMs - current.startedAt));
    if (timestamp - lastMovementSampleAtRef.current >= 90 && (current.movement?.length ?? 0) < 600) {
      current.movement?.push({
        atMs: Math.max(0, Math.min(120_000, elapsedMs - current.startedAt)),
        direction: bow.direction === 1 ? 1 : bow.direction === -1 ? -1 : 0,
        speed: Math.max(0, Math.min(1, bow.speed)),
        pressure: Math.max(0, Math.min(1, bow.pressureProxy)),
      });
      lastMovementSampleAtRef.current = timestamp;
    }
    if (timestamp - lastRecordingUiUpdateRef.current > 900) {
      lastRecordingUiUpdateRef.current = timestamp;
      setRecording([...recordedNotesRef.current, { ...current, movement: [...(current.movement ?? [])] }]);
    }
  }, [finishCurrentRecording]);

  const ensureAudio = useCallback(async () => {
    if (!audioRef.current) {
      audioRef.current = new BowedStringAudio();
      audioRef.current.setTonePreset(settingsRef.current.tonePreset);
    }
    try {
      await audioRef.current.unlock();
      setAudioReady(true);
      setAudioError(false);
      return true;
    } catch {
      setAudioReady(false);
      setAudioError(true);
      return false;
    }
  }, []);

  const resetSession = useCallback(() => {
    musicRef.current = new MusicController();
    fingerboardRef.current = new FingerboardInterpreter(TUNINGS[settingsRef.current.tuningPreset]);
    bowTrackerRef.current = new BowMotionTracker();
    lastSavedRef.current = false;
    recordingEnabledRef.current = false;
    recordedNotesRef.current = [];
    activeRecordedNoteRef.current = null;
    recordingStartedAtRef.current = null;
    setRecordingEnabled(false);
    setRecording([]);
    setPerformanceState(emptyPerformanceState());
    setSessionStats(musicRef.current.summary());
  }, []);

  const updateCalibration = useCallback((next: CalibrationProfile) => {
    calibrationRef.current = next;
    setCalibration(next);
    safeWrite(() => saveCalibration(next));
  }, []);

  const updateSettings = useCallback((patch: Partial<StudioSettings>) => {
    const previous = settingsRef.current;
    const next = { ...previous, ...patch };
    settingsRef.current = next;
    setSettings(next);
    safeWrite(() => saveSettings(next));
    const handednessChanged = patch.handedness !== undefined && patch.handedness !== previous.handedness;
    const mirrorChanged = patch.mirror !== undefined && patch.mirror !== previous.mirror;
    const trackingModeChanged = patch.trackingMode !== undefined && patch.trackingMode !== previous.trackingMode;
    const markerCalibrationChanged = trackingModeChanged && ((previous.trackingMode === "hands") !== (next.trackingMode === "hands"));
    if (handednessChanged || mirrorChanged || markerCalibrationChanged) updateCalibration(emptyCalibration(next.handedness));
    if (handednessChanged || mirrorChanged || trackingModeChanged) bowTrackerRef.current.reset();
    if (patch.tuningPreset) fingerboardRef.current.setTuning(TUNINGS[patch.tuningPreset]);
    const current = audioControlRef.current;
    audioRef.current?.setTonePreset(next.tonePreset);
    audioRef.current?.setControl({ ...current, volume: next.volume, reverb: next.reverb });
  }, [updateCalibration]);

  const stopVisionWorker = useCallback(() => {
    if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
    animationRef.current = null;
    frameBusyRef.current = false;
    captureBusyRef.current = false;
    const worker = workerRef.current;
    workerRef.current = null;
    if (worker) {
      try {
        worker.postMessage({ type: "close" } satisfies WorkerInput);
        worker.terminate();
      } catch {
        // The worker may already have shut itself down.
      }
    }
    const video = videoRef.current;
    if (video) {
      video.pause();
      video.srcObject = null;
    }
  }, []);

  const completeSession = useCallback((exercise = "free play") => {
    if (recordingEnabledRef.current) {
      const elapsed = recordingStartedAtRef.current === null ? 0 : performance.now() - recordingStartedAtRef.current;
      finishCurrentRecording(elapsed);
      recordingEnabledRef.current = false;
      recordingStartedAtRef.current = null;
      setRecordingEnabled(false);
    }
    const summary = musicRef.current.summary();
    if (summary.notesPlayed > 0 && !lastSavedRef.current) {
      const recorded = recordedNotesRef.current;
      const next = safeWrite(() => saveSession({
        ...summary,
        savedAt: new Date().toISOString(),
        exercise,
        ...(recorded.length ? { recording: recorded } : {}),
      }));
      if (next) setSessions(next);
      lastSavedRef.current = true;
    }
    return summary;
  }, [finishCurrentRecording]);

  const startCamera = useCallback(async (exercise = "free play"): Promise<boolean> => {
    if (streamRef.current) {
      setMode("air");
      return true;
    }
    const requestId = ++cameraRequestRef.current;
    setMode("air");
    setCameraError(null);
    setCameraStatus("requesting");
    setVision(INITIAL_VISION);
    visionRef.current = INITIAL_VISION;
    handsRef.current = [];
    completeSession(exercise);
    resetSession();

    // Resume audio while this click still carries the browser's user activation.
    const audioPromise = ensureAudio();
    if (!navigator.mediaDevices?.getUserMedia) {
      if (cameraRequestRef.current === requestId) {
        setCameraError(classifyCameraError(undefined));
        setCameraStatus("error");
      }
      await audioPromise;
      return false;
    }
    try {
      const nextStream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: settingsRef.current.cameraFacing },
          width: { ideal: 960 },
          height: { ideal: 540 },
          frameRate: { ideal: 30, max: 30 },
        },
      });
      if (cameraRequestRef.current !== requestId) {
        nextStream.getTracks().forEach((track) => track.stop());
        return false;
      }
      streamRef.current = nextStream;
      setStream(nextStream);
      setCameraStatus("loading");
      await audioPromise;
      return cameraRequestRef.current === requestId && streamRef.current === nextStream;
    } catch (error) {
      if (cameraRequestRef.current === requestId) {
        setCameraError(classifyCameraError(error));
        setCameraStatus("error");
      }
      await audioPromise;
      return false;
    }
  }, [completeSession, ensureAudio, resetSession]);

  const stopCamera = useCallback((exercise = "free play") => {
    cameraRequestRef.current += 1;
    completeSession(exercise);
    sendJam?.({ type: "performance", active: false, midi: null, bowSpeed: 0, bowDirection: 0, pressure: 0.45 });
    stopVisionWorker();
    const current = streamRef.current;
    streamRef.current = null;
    current?.getTracks().forEach((track) => track.stop());
    setStream(null);
    setCameraStatus("idle");
    setCameraError(null);
    setPoseEnabled(false);
    setPoseLoading(false);
    setVision(INITIAL_VISION);
    visionRef.current = INITIAL_VISION;
    handsRef.current = [];
    const silent = { ...INITIAL_CONTROL, volume: settingsRef.current.volume, reverb: settingsRef.current.reverb };
    audioControlRef.current = silent;
    audioRef.current?.setControl(silent);
    setPerformanceState(emptyPerformanceState());
  }, [completeSession, sendJam, stopVisionWorker]);

  const startTouch = useCallback((exercise = "free play") => {
    cameraRequestRef.current += 1;
    completeSession(exercise);
    sendJam?.({ type: "performance", active: false, midi: null, bowSpeed: 0, bowDirection: 0, pressure: 0.45 });
    stopVisionWorker();
    const current = streamRef.current;
    streamRef.current = null;
    current?.getTracks().forEach((track) => track.stop());
    setStream(null);
    setCameraStatus("idle");
    setCameraError(null);
    setMode("touch");
    setVision(INITIAL_VISION);
    visionRef.current = INITIAL_VISION;
    handsRef.current = [];
    resetSession();
    // Create/resume Web Audio directly in the click handler for mobile autoplay policies.
    void ensureAudio();
  }, [completeSession, ensureAudio, resetSession, sendJam, stopVisionWorker]);

  const switchCamera = useCallback(async (facing: CameraFacing) => {
    const wasActive = Boolean(streamRef.current) || cameraStatus === "requesting" || cameraStatus === "loading";
    const requestId = ++cameraRequestRef.current;
    updateSettings({ cameraFacing: facing });
    if (!wasActive) return;
    const current = streamRef.current;
    streamRef.current = null;
    stopVisionWorker();
    current?.getTracks().forEach((track) => track.stop());
    setStream(null);
    setCameraStatus("requesting");
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError(classifyCameraError(undefined));
      setCameraStatus("error");
      return;
    }
    try {
      const nextStream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: facing },
          width: { ideal: 960 },
          height: { ideal: 540 },
          frameRate: { ideal: 30, max: 30 },
        },
      });
      if (cameraRequestRef.current !== requestId) {
        nextStream.getTracks().forEach((track) => track.stop());
        return;
      }
      streamRef.current = nextStream;
      setStream(nextStream);
      setCameraStatus("loading");
    } catch (error) {
      if (cameraRequestRef.current === requestId) {
        setCameraError(classifyCameraError(error));
        setCameraStatus("error");
      }
    }
  }, [cameraStatus, stopVisionWorker, updateSettings]);

  const captureCalibrationAnchor = useCallback((anchor: CalibrationAnchor): "captured" | "need-hand" | "need-marker" | "too-close" => {
    const currentSettings = settingsRef.current;
    if (currentSettings.trackingMode !== "hands") {
      const marker = anchor === "nut"
        ? visionRef.current.markers.nut
        : anchor === "bridge"
          ? visionRef.current.markers.bridge
          : anchor === "bow-start"
            ? visionRef.current.markers.bowFrog
            : visionRef.current.markers.bowTip;
      if (!marker || marker.confidence < 0.2) return "need-marker";
      try {
        updateCalibration(captureAnchor(calibrationRef.current, anchor, [marker.x, marker.y]));
        return "captured";
      } catch (error) {
        return error instanceof Error && error.message === "too-close" ? "too-close" : "need-marker";
      }
    }
    const side = anchor === "nut" || anchor === "bridge"
      ? violinHandSide(currentSettings.handedness)
      : bowHandSide(currentSettings.handedness);
    const hand = handForSide(handsRef.current, side, currentSettings.mirror);
    if (!hand) return "need-hand";
    const landmark = hand.landmarks[anchor === "nut" || anchor === "bridge" ? 8 : 0];
    try {
      const next = captureAnchor(calibrationRef.current, anchor, [landmark.x, landmark.y]);
      updateCalibration(next);
      return "captured";
    } catch (error) {
      return error instanceof Error && error.message === "too-close" ? "too-close" : "need-hand";
    }
  }, [updateCalibration]);

  const clearCalibration = useCallback(() => {
    updateCalibration(emptyCalibration(settingsRef.current.handedness));
  }, [updateCalibration]);

  const playTouch = useCallback((stringIndex: number, progress: number) => {
    if (!audioRef.current) {
      audioRef.current = new BowedStringAudio();
      audioRef.current.setTonePreset(settingsRef.current.tonePreset);
    }
    if (audioRef.current.state !== "running") void audioRef.current.unlock().then(() => setAudioReady(true)).catch(() => setAudioError(true));
    const currentSettings = settingsRef.current;
    const midi = touchMidi(TUNINGS[currentSettings.tuningPreset][stringIndex], progress) + currentSettings.tuningCents / 100;
    const note = makeTouchNote(stringIndex, midi);
    const bow = { active: true, direction: 1, speed: 0.7, velocity: 0.7, acceleration: 0, pressureProxy: 0.55, confidence: 1 };
    const timestamp = performance.now();
    const [nextState, nextControl] = musicRef.current.update(note, bow, timestamp / 1000, currentSettings);
    recordPerformanceFrame(nextState.playing ? note : null, bow, timestamp);
    sendJam?.({ type: "performance", active: nextState.playing, midi: nextState.playing ? nextState.midi : null, bowSpeed: nextState.bowSpeed, bowDirection: nextState.playing ? bow.direction as -1 | 0 | 1 : 0, pressure: bow.pressureProxy });
    audioControlRef.current = nextControl;
    if (!isReplayingRef.current) audioRef.current.setControl(mutedRef.current ? { ...nextControl, active: false, bowSpeed: 0 } : nextControl);
    setPerformanceState(nextState);
    const now = performance.now();
    if (now - lastStatsUpdateRef.current > 350) {
      lastStatsUpdateRef.current = now;
      setSessionStats(musicRef.current.summary());
    }
  }, [recordPerformanceFrame, sendJam]);

  const stopTouch = useCallback(() => {
    const timestamp = performance.now();
    const [nextState, nextControl] = musicRef.current.update(null, emptyBowMovement(), timestamp / 1000, settingsRef.current);
    recordPerformanceFrame(null, emptyBowMovement(), timestamp);
    sendJam?.({ type: "performance", active: false, midi: null, bowSpeed: 0, bowDirection: 0, pressure: 0.45 });
    audioControlRef.current = nextControl;
    if (!isReplayingRef.current) audioRef.current?.setControl(nextControl);
    setPerformanceState(nextState);
  }, [recordPerformanceFrame, sendJam]);

  const toggleMute = useCallback(() => {
    const next = !mutedRef.current;
    mutedRef.current = next;
    setMuted(next);
    const control = audioControlRef.current;
    audioRef.current?.setControl(next ? { ...control, active: false, bowSpeed: 0 } : control);
  }, []);

  const testSound = useCallback(async () => {
    if (!audioRef.current) {
      audioRef.current = new BowedStringAudio();
      audioRef.current.setTonePreset(settingsRef.current.tonePreset);
    }
    try {
      setAudioError(false);
      await audioRef.current.testNote(settingsRef.current.volume, settingsRef.current.reverb);
      setAudioReady(true);
    } catch {
      setAudioReady(false);
      setAudioError(true);
    }
  }, []);

  const toggleRecording = useCallback(() => {
    if (recordingEnabledRef.current) {
      const elapsed = recordingStartedAtRef.current === null ? 0 : performance.now() - recordingStartedAtRef.current;
      finishCurrentRecording(elapsed);
      recordingEnabledRef.current = false;
      recordingStartedAtRef.current = null;
      setRecordingEnabled(false);
      setRecording([...recordedNotesRef.current]);
      return;
    }
    recordedNotesRef.current = [];
    activeRecordedNoteRef.current = null;
    recordingStartedAtRef.current = null;
    lastMovementSampleAtRef.current = 0;
    setRecording([]);
    recordingEnabledRef.current = true;
    setRecordingEnabled(true);
  }, [finishCurrentRecording]);

  const stopReplay = useCallback(() => {
    replayTimersRef.current.forEach((timer) => window.clearTimeout(timer));
    replayTimersRef.current = [];
    isReplayingRef.current = false;
    setIsReplaying(false);
    if (audioRef.current) {
      audioRef.current.setControl({ ...INITIAL_CONTROL, volume: settingsRef.current.volume, reverb: settingsRef.current.reverb });
    }
  }, []);

  const replayRecording = useCallback(async (notes: RecordedNote[]) => {
    if (!notes.length || !(await ensureAudio())) return;
    stopReplay();
    isReplayingRef.current = true;
    setIsReplaying(true);
    let latestEnd = 0;
    const schedule = (atMs: number, callback: () => void) => {
      const timer = window.setTimeout(callback, Math.max(0, Math.min(120_000, atMs)));
      replayTimersRef.current.push(timer);
    };
    const sorted = [...notes].sort((a, b) => a.startedAt - b.startedAt).slice(0, 2000);
    for (const note of sorted) {
      const startAt = Math.max(0, Math.min(120_000, note.startedAt));
      const duration = Math.max(80, Math.min(120_000, note.durationMs));
      const endAt = Math.min(120_000, startAt + duration);
      const movement = note.movement?.length ? note.movement.slice(0, 600) : [{ atMs: 0, direction: 1 as const, speed: 0.58, pressure: 0.5 }];
      const applyMovement = (frame: NonNullable<RecordedNote["movement"]>[number]) => {
        const speed = frame.speed > 0 ? frame.speed : 0.34;
        audioRef.current?.setControl({
          ...INITIAL_CONTROL,
          frequency: midiToHz(note.midi + settingsRef.current.tuningCents / 100),
          active: true,
          bowSpeed: speed,
          bowDirection: frame.direction,
          pressureProxy: frame.pressure,
          volume: settingsRef.current.volume,
          reverb: settingsRef.current.reverb,
        });
      };
      schedule(startAt, () => applyMovement(movement[0]));
      movement.slice(1).forEach((frame) => schedule(startAt + Math.min(duration, frame.atMs), () => applyMovement(frame)));
      schedule(endAt, () => audioRef.current?.setControl({ ...INITIAL_CONTROL, volume: settingsRef.current.volume, reverb: settingsRef.current.reverb }));
      latestEnd = Math.max(latestEnd, endAt);
    }
    const finishTimer = window.setTimeout(() => {
      replayTimersRef.current = [];
      isReplayingRef.current = false;
      setIsReplaying(false);
      audioRef.current?.setControl({ ...INITIAL_CONTROL, volume: settingsRef.current.volume, reverb: settingsRef.current.reverb });
    }, latestEnd + 80);
    replayTimersRef.current.push(finishTimer);
  }, [ensureAudio, stopReplay]);

  const triggerClick = useCallback((accented = false) => {
    audioRef.current?.triggerClick(accented);
  }, []);

  const installApp = useCallback(async (): Promise<boolean> => {
    if (!installPrompt) return false;
    await installPrompt.prompt();
    const choice = await installPrompt.userChoice;
    setInstallPrompt(null);
    return choice.outcome === "accepted";
  }, [installPrompt]);

  useEffect(() => {
    if (skipNextSettingsPersistRef.current) {
      skipNextSettingsPersistRef.current = false;
      return;
    }
    safeWrite(() => saveSettings(settings));
  }, [settings]);

  useEffect(() => {
    const video = videoRef.current;
    if (!stream || !video) return;
    let disposed = false;
    let modelReady = false;
    let videoReady = false;
    let animationId: number | null = null;
    let lastSubmitted = 0;
    let worker: Worker;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { alpha: false, desynchronized: true });
    if (!context) {
      setCameraError("vision");
      setCameraStatus("error");
      return;
    }
    frameBusyRef.current = false;
    captureBusyRef.current = false;
    setCameraStatus("loading");

    try {
      worker = new Worker(new URL("../vision/vision.worker.ts", import.meta.url), { type: "module", name: "air-violin-vision" });
    } catch {
      setCameraError("vision");
      setCameraStatus("error");
      return;
    }
    workerRef.current = worker;

    const beginLoop = () => {
      if (disposed || !modelReady || !videoReady) return;
      const tick = (now: number) => {
        if (disposed) return;
        animationId = requestAnimationFrame(tick);
        animationRef.current = animationId;
        if (frameBusyRef.current || captureBusyRef.current || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || now - lastSubmitted < 52) return;
        const width = Math.min(video.videoWidth || 640, 640);
        const height = Math.max(1, Math.round(width * (video.videoHeight || 480) / (video.videoWidth || 640)));
        canvas.width = width;
        canvas.height = height;
        context.save();
        if (settingsRef.current.mirror) {
          // Match the CSS-mirrored preview so worker landmarks are already in overlay coordinates.
          context.translate(width, 0);
          context.scale(-1, 1);
        }
        context.drawImage(video, 0, 0, width, height);
        context.restore();
        captureBusyRef.current = true;
        lastSubmitted = now;
        const timestamp = Math.max(Math.round(now), lastTimestampRef.current + 1);
        lastTimestampRef.current = timestamp;
        void createImageBitmap(canvas).then((bitmap) => {
          captureBusyRef.current = false;
          if (disposed || workerRef.current !== worker) {
            bitmap.close();
            return;
          }
          frameBusyRef.current = true;
          worker.postMessage({ type: "frame", bitmap, timestamp } satisfies WorkerInput, [bitmap]);
        }).catch(() => {
          captureBusyRef.current = false;
        });
      };
      if (animationId === null) animationId = requestAnimationFrame(tick);
      animationRef.current = animationId;
    };

    const handleFrame = (message: Extract<WorkerOutput, { type: "frame" }>) => {
      frameBusyRef.current = false;
      const currentVision: VisionSnapshot = {
        hands: message.hands,
        pose: message.pose,
        markers: message.markers,
        fps: message.fps,
        timestamp: message.timestamp,
      };
      handsRef.current = currentVision.hands;
      visionRef.current = currentVision;
      const currentSettings = settingsRef.current;
      fingerboardRef.current.setTuning(TUNINGS[currentSettings.tuningPreset]);
      const instrument = handForSide(currentVision.hands, violinHandSide(currentSettings.handedness), currentSettings.mirror);
      const bowHand = handForSide(currentVision.hands, bowHandSide(currentSettings.handedness), currentSettings.mirror);
      const nowSeconds = message.timestamp / 1000;
      const finger = fingerboardRef.current.update(instrument, calibrationRef.current, nowSeconds);
      const bow = bowTrackerRef.current.update(
        bowHand,
        calibrationRef.current,
        nowSeconds,
        currentVision.pose,
        bowHandSide(currentSettings.handedness),
        currentSettings.trackingMode === "hands" ? null : bowMarkerCenter(currentVision.markers),
        currentSettings.trackingMode,
      );
      const [nextState, nextControl] = musicRef.current.update(finger, bow, nowSeconds, currentSettings);
      recordPerformanceFrame(nextState.playing ? finger : null, bow, message.timestamp);
      sendJam?.({ type: "performance", active: nextState.playing, midi: nextState.playing ? nextState.midi : null, bowSpeed: nextState.bowSpeed, bowDirection: nextState.playing ? bow.direction as -1 | 0 | 1 : 0, pressure: bow.pressureProxy });
      audioControlRef.current = nextControl;
      if (!isReplayingRef.current) audioRef.current?.setControl(mutedRef.current ? { ...nextControl, active: false, bowSpeed: 0 } : nextControl);

      const now = performance.now();
      if (now - lastUiUpdateRef.current >= 85) {
        lastUiUpdateRef.current = now;
        setVision(currentVision);
        setPerformanceState(nextState);
      }
      if (now - lastStatsUpdateRef.current >= 350) {
        lastStatsUpdateRef.current = now;
        setSessionStats(musicRef.current.summary());
      }
    };

    worker.onmessage = (event: MessageEvent<WorkerOutput>) => {
      const message = event.data;
      if (message.type === "ready") {
        modelReady = true;
        setPoseEnabled(message.poseAssist);
        setPoseLoading(false);
        setCameraError(null);
        if (videoReady) setCameraStatus("ready");
        beginLoop();
      } else if (message.type === "pose-state") {
        setPoseEnabled(message.enabled);
        setPoseLoading(false);
      } else if (message.type === "frame") {
        handleFrame(message);
      } else if (message.type === "error") {
        frameBusyRef.current = false;
        if (message.scope === "init") {
          setCameraError("vision");
          setCameraStatus("error");
        } else if (message.scope === "pose") {
          setPoseLoading(false);
          setPoseEnabled(false);
          if (settingsRef.current.poseAssist) updateSettings({ poseAssist: false });
        }
      }
    };
    worker.onerror = () => {
      setCameraError("vision");
      setCameraStatus("error");
    };

    const beginVideo = () => {
      if (disposed) return;
      void video.play().then(() => {
        if (disposed) return;
        videoReady = true;
        if (modelReady) setCameraStatus("ready");
        beginLoop();
      }).catch(() => {
        setCameraError("permission");
        setCameraStatus("error");
      });
    };
    video.muted = true;
    video.playsInline = true;
    video.srcObject = stream;
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) beginVideo();
    else video.addEventListener("loadedmetadata", beginVideo, { once: true });

    const origin = location.origin;
    worker.postMessage({
      type: "init",
      wasmBase: `${origin}/wasm/tasks-vision-1.4.0`,
      handModel: `${origin}/models/hand_landmarker.task`,
      poseModel: `${origin}/models/pose_landmarker_lite.task`,
      poseAssist: settingsRef.current.poseAssist,
      stickAssist: settingsRef.current.trackingMode !== "hands",
    } satisfies WorkerInput);

    return () => {
      disposed = true;
      if (animationId !== null) cancelAnimationFrame(animationId);
      if (animationRef.current === animationId) animationRef.current = null;
      if (workerRef.current === worker) workerRef.current = null;
      frameBusyRef.current = false;
      captureBusyRef.current = false;
      video.removeEventListener("loadedmetadata", beginVideo);
      video.pause();
      if (video.srcObject === stream) video.srcObject = null;
      try {
        worker.postMessage({ type: "close" } satisfies WorkerInput);
        worker.terminate();
      } catch {
        // The stream may be changing while the browser exits the page.
      }
      if (streamRef.current === stream) {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    };
  }, [stream, updateSettings, recordPerformanceFrame, sendJam]);

  useEffect(() => {
    if (cameraStatus === "ready" && workerRef.current) {
      workerRef.current.postMessage({ type: "markers", enabled: settings.trackingMode !== "hands" } satisfies WorkerInput);
    }
  }, [cameraStatus, settings.trackingMode]);

  useEffect(() => {
    if (cameraStatus === "ready" && settings.poseAssist && workerRef.current && !poseEnabled) {
      setPoseLoading(true);
      workerRef.current.postMessage({ type: "pose", enabled: true } satisfies WorkerInput);
    }
    if (cameraStatus === "ready" && !settings.poseAssist && workerRef.current && poseEnabled) {
      setPoseLoading(false);
      workerRef.current.postMessage({ type: "pose", enabled: false } satisfies WorkerInput);
    }
  }, [cameraStatus, poseEnabled, settings.poseAssist]);

  useEffect(() => {
    const handler = (event: Event) => {
      event.preventDefault();
      setInstallPrompt(event as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    void navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }, []);

  useEffect(() => () => {
    cameraRequestRef.current += 1;
    const current = streamRef.current;
    current?.getTracks().forEach((track) => track.stop());
    replayTimersRef.current.forEach((timer) => window.clearTimeout(timer));
    replayTimersRef.current = [];
    void audioRef.current?.dispose();
  }, []);

  const captureCalibration = useCallback((anchor: CalibrationAnchor) => captureCalibrationAnchor(anchor), [captureCalibrationAnchor]);

  const getAudioControl = useCallback(() => audioControlRef.current, []);

  const eraseLocalData = useCallback(() => {
    const defaults = { ...DEFAULT_SETTINGS };
    const clearedCalibration = emptyCalibration(defaults.handedness);
    skipNextSettingsPersistRef.current = true;
    safeWrite(() => clearStudioData());
    settingsRef.current = defaults;
    calibrationRef.current = clearedCalibration;
    setSettings(defaults);
    setCalibration(clearedCalibration);
    setSessions([]);
    resetSession();
    const silent = { ...INITIAL_CONTROL, volume: defaults.volume, reverb: defaults.reverb };
    audioControlRef.current = silent;
    audioRef.current?.setTonePreset(defaults.tonePreset);
    audioRef.current?.setControl(silent);
  }, [resetSession]);

  return {
    settings,
    updateSettings,
    calibration,
    captureCalibration,
    clearCalibration,
    calibrationComplete: calibrationComplete(calibration),
    cameraStatus,
    cameraError,
    stream,
    videoRef,
    vision,
    performance: performanceState,
    sessionStats,
    sessions,
    recordingEnabled,
    recording,
    isReplaying,
    mode,
    muted,
    audioReady,
    audioError,
    poseLoading,
    poseEnabled,
    installAvailable: Boolean(installPrompt),
    startCamera,
    stopCamera,
    startTouch,
    switchCamera,
    playTouch,
    stopTouch,
    toggleMute,
    testSound,
    toggleRecording,
    replayRecording,
    stopReplay,
    triggerClick,
    unlockAudio: ensureAudio,
    completeSession,
    installApp,
    eraseLocalData,
    getAudioControl,
  };
}

declare global {
  interface BeforeInstallPromptEvent extends Event {
    prompt: () => Promise<void>;
    userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
  }
}
