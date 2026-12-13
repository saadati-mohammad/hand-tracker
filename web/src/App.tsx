import { useCallback, useEffect, useRef, useState } from "react";
import type { CSSProperties, KeyboardEvent } from "react";
import { CalibrationPanel } from "./components/CalibrationPanel";
import { CameraStage } from "./components/CameraStage";
import { ExplorePanel } from "./components/ExplorePanel";
import { Icon, type IconName } from "./components/Icons";
import { InstrumentDiagram } from "./components/InstrumentDiagram";
import { Landing } from "./components/Landing";
import { PracticePanel } from "./components/PracticePanel";
import { SettingsPanel } from "./components/SettingsPanel";
import { TouchBoard } from "./components/TouchBoard";
import { TopBar } from "./components/TopBar";
import { copy, type CopyKey } from "./i18n";
import { loadLanguage, saveLanguage } from "./persistence";
import { createPracticeProgress, EXERCISES, practiceObservationDelay, practiceObserve, type Exercise, type PracticeProgress } from "./practice";
import type { Language, RecordedNote } from "./types";
import { TUNINGS } from "./violin/geometry";
import { useStudio } from "./violin/useStudio";
import { useJam } from "./violin/useJam";

export type StudioTab = "live" | "practice" | "discover" | "calibrate" | "settings";

type Screen = "home" | "studio";

function noteStatusKey(status: string): CopyKey {
  if (status === "steady-lock") return "qualityNeedsWork";
  if (status === "move-bow") return "moveBow";
  if (status === "bowing") return "bowing";
  if (status === "tracking") return "tracking";
  return "noHands";
}

const NAV: Array<{ id: StudioTab; icon: IconName; label: CopyKey }> = [
  { id: "live", icon: "music", label: "live" },
  { id: "practice", icon: "practice", label: "practice" },
  { id: "discover", icon: "sparkles", label: "discover" },
  { id: "calibrate", icon: "calibrate", label: "calibrate" },
  { id: "settings", icon: "settings", label: "settings" },
];

function LivePanel({ studio, t, language, onTab, onShare }: {
  studio: ReturnType<typeof useStudio>;
  t: (key: string) => string;
  language: Language;
  onTab: (tab: StudioTab) => void;
  onShare: () => void;
}) {
  const state = studio.performance;
  const playing = state.playing;
  const quality = Math.round(state.trackingQuality * 100);
  const visibleMarkers = Object.values(studio.vision.markers).filter((marker) => marker !== null);
  const markerQuality = visibleMarkers.length ? Math.round(visibleMarkers.reduce((sum, marker) => sum + (marker?.confidence ?? 0), 0) / visibleMarkers.length * 100) : 0;
  return (
    <section className="live-panel panel-section">
      <div className="panel-section-heading panel-section-heading-compact">
        <div><p className="eyebrow">{t("nowPlaying")}</p><h1>{t("studioTitle")}</h1></div>
        <button className={`sound-toggle ${studio.muted ? "is-muted" : ""}`} onClick={studio.toggleMute} aria-label={studio.muted ? t("soundActive") : t("muted")} title={studio.muted ? t("soundActive") : t("muted")}><Icon name={studio.muted ? "volume-off" : "volume"} size={18} /></button>
      </div>

      <div className={`note-display-card ${playing ? "is-playing" : ""}`}>
        <div className="note-display-top">
          <span className="note-status-label"><i className={playing ? "is-live" : ""} />{playing ? t("soundActive") : t("awaitingNote")}</span>
          <span className="note-tuning-label">{state.stringName !== "—" ? `${t("string")} ${state.stringName}` : t("string")}</span>
        </div>
        <div className="note-display-main" dir="ltr">
          <strong>{state.noteLabel}</strong>
          <span>{state.frequency > 0 ? `${state.frequency.toFixed(1)} Hz` : t("noNote")}</span>
        </div>
        <div className="note-waveform" aria-hidden="true">
          {Array.from({ length: 36 }, (_, index) => <i key={index} className={(playing && index % 3 !== 1) ? "is-lit" : ""} style={{ "--bar-height": `${12 + ((index * 13 + 5) % 37)}%`, "--bar-delay": `${(index % 11) * 0.035}s` } as CSSProperties} />)}
        </div>
        <div className="note-display-bottom">
          <span>{t("finger")}: <strong>{state.finger === "open" ? t("openString") : state.finger === "touch" ? t("touchMode") : state.finger}</strong></span>
          <span>{t("bow")}: <strong>{playing ? `${Math.round(state.bowSpeed * 100)}%` : t("moveBow")}</strong></span>
        </div>
      </div>

      <div className="take-actions" aria-label={t("recordTake")}>
        <div className="take-record-row">
          <button className={`button button-small ${studio.recordingEnabled ? "button-recording" : "button-outline"}`} aria-pressed={studio.recordingEnabled} onClick={studio.toggleRecording}><Icon name={studio.recordingEnabled ? "stop" : "note"} size={15} />{studio.recordingEnabled ? t("stopRecording") : t("recordTake")}</button>
          <span className={studio.recordingEnabled ? "recording-status is-recording" : "recording-status"}>{studio.recordingEnabled ? t("recordingOn") : t("recordingOff")}</span>
        </div>
        <div className="take-button-row">
          {studio.isReplaying ? <button className="button button-quiet button-small" onClick={studio.stopReplay}><Icon name="stop" size={14} />{t("stopReplay")}</button> : <button className="button button-quiet button-small" disabled={!studio.recording.length || studio.recordingEnabled} onClick={() => void studio.replayRecording(studio.recording)}><Icon name="play" size={14} />{t("replayTake")}</button>}
          <button className="button button-quiet button-small" disabled={studio.sessionStats.notesPlayed === 0} onClick={onShare}><Icon name="external" size={14} />{t("shareSession")}</button>
        </div>
        <p>{t("shareConsentNote")}</p>
      </div>

      <div className="live-readouts">
        <div className="readout-card"><span className="readout-icon readout-mint"><Icon name="target" size={16} /></span><div><small>{t("trackingQuality")}</small><strong>{quality}%</strong></div><div className="mini-progress"><span style={{ width: `${quality}%` }} /></div></div>
        <div className="readout-card"><span className="readout-icon readout-lilac"><Icon name="wave" size={16} /></span><div><small>{t("vibrato")}</small><strong>{state.vibratoCents >= 5 ? `${Math.round(state.vibratoCents)}¢` : "—"}</strong></div></div>
        {studio.settings.trackingMode !== "hands" && <div className="readout-card marker-readout"><span className="readout-icon readout-blue"><Icon name="target" size={16} /></span><div><small>{t("markerTrackingQuality")}</small><strong>{visibleMarkers.length}/4 · {markerQuality}%</strong></div></div>}
      </div>

      <InstrumentDiagram performance={state} settings={studio.settings} t={t} />

      <div className="status-coach-card">
        <span className="coach-spark"><Icon name="sparkle" size={17} /></span>
        <div><strong>{t(noteStatusKey(state.status))}</strong><p>{studio.mode === "touch" ? t("touchInstruction") : t("cameraHint")}</p></div>
      </div>

      <button className="button button-outline button-full practice-cta" onClick={() => onTab("practice")}><Icon name="practice" size={17} />{t("practice")}<Icon name="arrow" size={16} /></button>
      <SessionStrip stats={studio.sessionStats} t={t} />
      <RecentSessions sessions={studio.sessions} t={t} language={language} onReplay={studio.replayRecording} />
      {language === "fa" && <span className="language-note" aria-hidden="true">AIR VIOLIN · ON-DEVICE MUSIC</span>}
    </section>
  );
}

function SessionStrip({ stats, t }: { stats: ReturnType<typeof useStudio>["sessionStats"]; t: (key: string) => string }) {
  return (
    <div className="session-strip">
      <div><span>{t("sessionNotes")}</span><strong>{stats.notesPlayed}</strong></div>
      <div><span>{t("bowedTime")}</span><strong>{stats.bowedSeconds.toFixed(1)}s</strong></div>
      <div><span>{t("strokes")}</span><strong>{stats.bowDirectionChanges}</strong></div>
    </div>
  );
}

function RecentSessions({ sessions, t, language, onReplay }: {
  sessions: ReturnType<typeof useStudio>["sessions"];
  t: (key: string) => string;
  language: Language;
  onReplay: (recording: RecordedNote[]) => void;
}) {
  const recent = sessions.slice(0, 3);
  return (
    <section className="recent-sessions-card" aria-label={t("recentSessions")}>
      <div className="recent-sessions-heading"><strong>{t("recentSessions")}</strong><span>{sessions.length}</span></div>
      {recent.length === 0 ? (
        <p className="recent-session-empty">{t("noSessions")}</p>
      ) : (
        <ul>
          {recent.map((session, index) => {
            const exercise = EXERCISES.find((item) => item.key === session.exercise);
            const date = new Date(session.savedAt);
            const locale = { fa: "fa-IR", ar: "ar", es: "es-ES", fr: "fr-FR", en: "en-GB" }[language];
            const dateLabel = Number.isNaN(date.getTime()) ? "" : new Intl.DateTimeFormat(locale, { month: "short", day: "numeric" }).format(date);
            const recordedNotes = session.recording;
            return (
              <li key={`${session.savedAt}-${index}`}>
                <div className="recent-session-top"><span>{exercise ? t(exercise.titleKey) : session.exercise}</span><time>{dateLabel}</time></div>
                <div className="recent-session-stats"><strong>{session.notesPlayed} {t("sessionNotes")}</strong><span>{session.bowedSeconds.toFixed(1)}s {t("bowedTime")}</span></div>
                {recordedNotes?.length ? <button className="text-button recent-session-replay" onClick={() => onReplay(recordedNotes)}><Icon name="play" size={13} />{t("replayTake")}</button> : null}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

function PrivacyDialog({ t, onClose }: { t: (key: string) => string; onClose: () => void }) {
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeButtonRef.current?.focus();
    return () => previousFocus?.focus();
  }, []);

  const handleDialogKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key !== "Tab") return;

    const focusable = event.currentTarget.querySelectorAll<HTMLElement>(
      "button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])",
    );
    const first = focusable.item(0);
    const last = focusable.item(focusable.length - 1);
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last?.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first?.focus();
    }
  };

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="privacy-dialog" role="dialog" aria-modal="true" aria-labelledby="privacy-dialog-title" onKeyDown={handleDialogKeyDown}>
        <button ref={closeButtonRef} className="dialog-close" onClick={onClose} aria-label={t("close")}><Icon name="close" size={19} /></button>
        <span className="dialog-shield"><Icon name="shield" size={26} /></span>
        <p className="eyebrow">{t("privacy")}</p>
        <h2 id="privacy-dialog-title">{t("consentTitle")}</h2>
        <p>{t("consentBody")}</p>
        <ul>
          <li><Icon name="camera" size={16} />{t("sourceNotice")}</li>
          <li><Icon name="mic-off" size={16} />{t("micNotUsed")}</li>
          <li><Icon name="lock" size={16} />{t("settingsIntro")}</li>
        </ul>
        <button className="button button-primary button-full" onClick={onClose}>{t("consentContinue")}<Icon name="check" size={16} /></button>
      </section>
    </div>
  );
}

function Toast({ message, onClose, t }: { message: string; onClose: () => void; t: (key: string) => string }) {
  useEffect(() => {
    const timer = window.setTimeout(onClose, 3800);
    return () => window.clearTimeout(timer);
  }, [message, onClose]);
  return <div className="toast-message" role="status"><span><Icon name="check" size={17} /></span>{message}<button onClick={onClose} aria-label={t("closeNotification")}><Icon name="close" size={15} /></button></div>;
}

export default function App() {
  const jam = useJam();
  const studio = useStudio(jam.send);
  const [screen, setScreen] = useState<Screen>("home");
  const [tab, setTab] = useState<StudioTab>("live");
  const [language, setLanguage] = useState<Language>(() => loadLanguage());
  const [privacyOpen, setPrivacyOpen] = useState(false);
  const [toast, setToast] = useState("");
  const [practice, setPractice] = useState<PracticeProgress>(() => createPracticeProgress());
  const practiceRef = useRef(practice);
  practiceRef.current = practice;
  const lastPracticeMidi = useRef<number | null>(null);
  const pendingPracticeMidi = useRef<number | null>(null);
  const practiceObservationTimer = useRef<number | null>(null);
  const lastPracticeObservationAt = useRef(Number.NEGATIVE_INFINITY);

  useEffect(() => {
    if (jam.role === "guest" && jam.responseLink) {
      setScreen("studio");
      setTab("discover");
    }
  }, [jam.role, jam.responseLink]);

  const clearPracticeObservation = useCallback(() => {
    pendingPracticeMidi.current = null;
    if (practiceObservationTimer.current !== null) {
      window.clearTimeout(practiceObservationTimer.current);
      practiceObservationTimer.current = null;
    }
  }, []);

  const t = useCallback((key: string) => copy(language, key as CopyKey), [language]);

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "fa" || language === "ar" ? "rtl" : "ltr";
    document.title = t("appTitle");
    try {
      saveLanguage(language);
    } catch {
      // Private browsing may disable persistent storage; the app still works in memory.
    }
  }, [language, t]);

  const changeLanguage = useCallback((next: Language) => setLanguage(next), []);

  const openAirStudio = useCallback(() => {
    setScreen("studio");
    setTab("live");
    void studio.startCamera(practiceRef.current.exercise.key);
  }, [studio]);

  const openTouchStudio = useCallback(() => {
    setScreen("studio");
    setTab("live");
    studio.startTouch(practiceRef.current.exercise.key);
  }, [studio]);

  const goHome = useCallback(() => {
    studio.completeSession(practiceRef.current.exercise.key);
    if (studio.mode === "touch") studio.stopTouch();
    else if (studio.stream || studio.cameraStatus !== "idle") studio.stopCamera(practiceRef.current.exercise.key);
    setScreen("home");
    setTab("live");
  }, [studio]);

  const selectTab = useCallback((next: StudioTab) => {
    setTab(next);
    if (next === "calibrate" && (!studio.stream || studio.mode === "touch")) {
      setScreen("studio");
      if (studio.mode === "touch" || studio.cameraStatus === "idle" || studio.cameraStatus === "error") {
        void studio.startCamera(practiceRef.current.exercise.key);
      }
    }
  }, [studio]);

  const retryCamera = useCallback(() => {
    if (studio.stream) studio.stopCamera(practiceRef.current.exercise.key);
    void studio.startCamera(practiceRef.current.exercise.key);
  }, [studio]);

  const changePractice = useCallback((next: PracticeProgress) => {
    const previous = practiceRef.current;
    if (next.exercise.key !== previous.exercise.key || next.attempts < previous.attempts || next.targetIndex < previous.targetIndex) {
      lastPracticeMidi.current = null;
      lastPracticeObservationAt.current = Number.NEGATIVE_INFINITY;
      clearPracticeObservation();
    }
    practiceRef.current = next;
    setPractice(next);
  }, [clearPracticeObservation]);

  const chooseExercise = useCallback((exercise: Exercise) => {
    changePractice({ ...practiceRef.current, exercise, targetIndex: 0, hits: 0, attempts: 0, bestCentsError: null, repeatStart: null, repeatEnd: null });
    setTab("practice");
  }, [changePractice]);

  useEffect(() => {
    if (practice.exercise.key !== "open") return;
    const midiNotes = TUNINGS[studio.settings.tuningPreset];
    setPractice((current) => {
      if (current.exercise.key !== "open") return current;
      const next = { ...current, exercise: { ...current.exercise, midiNotes }, targetIndex: 0 };
      practiceRef.current = next;
      return next;
    });
  }, [practice.exercise.key, studio.settings.tuningPreset]);

  useEffect(() => {
    const midi = studio.performance.midi;
    if (tab !== "practice" || !studio.performance.playing || midi === null || practice.exercise.midiNotes.length === 0) {
      lastPracticeMidi.current = null;
      lastPracticeObservationAt.current = Number.NEGATIVE_INFINITY;
      clearPracticeObservation();
      return;
    }
    if (lastPracticeMidi.current !== null && Math.abs(midi - lastPracticeMidi.current) < 0.42) {
      clearPracticeObservation();
      return;
    }

    // Keep the latest candidate, but score no more often than roughly three times a second.
    pendingPracticeMidi.current = midi;
    if (practiceObservationTimer.current !== null) return;
    const delay = practiceObservationDelay(performance.now(), lastPracticeObservationAt.current);
    practiceObservationTimer.current = window.setTimeout(() => {
      practiceObservationTimer.current = null;
      const candidate = pendingPracticeMidi.current;
      pendingPracticeMidi.current = null;
      if (candidate === null || (lastPracticeMidi.current !== null && Math.abs(candidate - lastPracticeMidi.current) < 0.42)) return;
      lastPracticeMidi.current = candidate;
      lastPracticeObservationAt.current = performance.now();
      setPractice((current) => {
        const next = { ...current };
        practiceObserve(next, candidate, true);
        practiceRef.current = next;
        return next;
      });
    }, delay);
  }, [studio.performance.playing, studio.performance.midi, tab, practice.exercise.key, practice.targetIndex, clearPracticeObservation]);

  useEffect(() => () => {
    clearPracticeObservation();
  }, [clearPracticeObservation]);

  useEffect(() => {
    if (tab !== "practice" || !practice.metronome) return;
    let beat = 1;
    studio.triggerClick(true);
    const interval = window.setInterval(() => {
      studio.triggerClick(beat % 4 === 0);
      beat += 1;
    }, 60_000 / practice.bpm);
    return () => window.clearInterval(interval);
  }, [tab, practice.metronome, practice.bpm, studio.triggerClick]);

  const install = useCallback(() => {
    void studio.installApp();
  }, [studio]);

  const shareSession = useCallback(async () => {
    const stats = studio.sessionStats;
    if (stats.notesPlayed === 0) return;
    const summary = `${t("brandShort")} · ${stats.notesPlayed} ${t("sessionNotes")} · ${stats.bowedSeconds.toFixed(1)}s ${t("bowedTime")} · ${stats.bowDirectionChanges} ${t("strokes")}`;
    try {
      if (navigator.share) await navigator.share({ title: t("brandShort"), text: summary });
      else if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(summary);
      else {
        const field = document.createElement("textarea");
        field.value = summary;
        field.style.position = "fixed";
        field.style.opacity = "0";
        document.body.append(field);
        field.select();
        const copied = document.execCommand("copy");
        field.remove();
        if (!copied) throw new Error("Clipboard unavailable");
      }
      setToast(t("shareDone"));
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setToast(t("shareFailed"));
    }
  }, [studio.sessionStats, t]);

  const onClearData = useCallback(() => {
    studio.eraseLocalData();
    setToast(t("dataCleared"));
  }, [studio, t]);

  const closeToast = useCallback(() => setToast(""), []);

  return (
    <div className={`app-shell ${screen === "studio" ? "is-studio-screen" : "is-home-screen"}`}>
      {screen === "home" ? (
        <Landing
          language={language}
          onLanguage={changeLanguage}
          onStartCamera={openAirStudio}
          onStartTouch={openTouchStudio}
          onPrivacy={() => setPrivacyOpen(true)}
          installAvailable={studio.installAvailable}
          onInstall={install}
        />
      ) : (
        <>
          <TopBar language={language} onLanguage={changeLanguage} status={studio.cameraStatus} mode={studio.mode} onHome={goHome} onInstall={install} installAvailable={studio.installAvailable} />
          <main className="studio-workspace" id="studio">
            <div className="studio-intro-row">
              <div className="studio-welcome"><p className="eyebrow">{t("studio")}</p><h1>{t("studioTitle")}</h1><p>{studio.mode === "air" ? t("cameraHint") : t("touchModeBody")}</p></div>
              <div className="mode-switcher" role="group" aria-label={t("airMode")}>
                <button className={studio.mode === "air" ? "is-selected" : ""} onClick={() => { if (studio.mode !== "air") void studio.startCamera(practiceRef.current.exercise.key); }}><Icon name="camera" size={16} />{t("airMode")}</button>
                <button className={studio.mode === "touch" ? "is-selected" : ""} onClick={() => { if (studio.mode !== "touch") studio.startTouch(practiceRef.current.exercise.key); }}><Icon name="touch" size={16} />{t("touchMode")}</button>
              </div>
            </div>
            <nav className="studio-tab-nav" aria-label={t("studio")}>
              {NAV.map((item) => (
                <button key={item.id} className={`studio-tab ${tab === item.id ? "is-active" : ""}`} onClick={() => selectTab(item.id)} aria-current={tab === item.id ? "page" : undefined}>
                  <Icon name={item.icon} size={18} /><span>{t(item.label)}</span>{tab === item.id && <i className="tab-indicator" />}
                </button>
              ))}
              <span className="tab-nav-spacer" />
              <span className="privacy-mini"><Icon name="shield" size={15} />{t("privateLabel")}</span>
            </nav>

            <div className={`studio-grid studio-tab-${tab}`}>
              <div className="studio-stage-column">
                <CameraStage
                  videoRef={studio.videoRef}
                  stream={studio.stream}
                  hands={studio.vision.hands}
                  markers={studio.vision.markers}
                  mirror={studio.settings.mirror}
                  showLandmarks={studio.settings.showLandmarks}
                  showMarkers={studio.settings.trackingMode !== "hands"}
                  mode={studio.mode}
                  status={studio.cameraStatus}
                  error={studio.cameraError}
                  fps={studio.vision.fps}
                  t={t}
                  onStart={openAirStudio}
                  onStop={() => studio.stopCamera(practiceRef.current.exercise.key)}
                  onSwitchTouch={openTouchStudio}
                  onRetry={retryCamera}
                />
                {studio.mode === "touch" && <TouchBoard settings={studio.settings} t={t} onPlay={studio.playTouch} onStop={studio.stopTouch} />}
                <div className="stage-support-row">
                  <span><Icon name="lock" size={15} />{t("privateLabel")}</span>
                  <span><Icon name="mic-off" size={15} />{t("micNotUsed")}</span>
                </div>
                {studio.audioError && <div className="audio-warning" role="alert"><Icon name="volume-off" size={16} />{t("browserNoAudio")}</div>}
              </div>

              <div className="studio-control-column">
                {tab === "live" && <LivePanel studio={studio} t={t} language={language} onTab={selectTab} onShare={() => void shareSession()} />}
                {tab === "practice" && <PracticePanel progress={practice} language={language} currentNote={studio.performance.noteLabel} onChange={(next) => { if (next.metronome && !practice.metronome) void studio.unlockAudio(); changePractice(next); }} />}
                {tab === "discover" && <ExplorePanel sessions={studio.sessions} stats={studio.sessionStats} t={t} onPractice={chooseExercise} jam={jam} />}
                {tab === "calibrate" && <CalibrationPanel profile={studio.calibration} ready={studio.calibrationComplete} cameraReady={studio.cameraStatus === "ready" && studio.mode === "air"} stickAssist={studio.settings.trackingMode !== "hands"} markers={studio.vision.markers} t={t} onCapture={studio.captureCalibration} onClear={studio.clearCalibration} />}
                {tab === "settings" && <SettingsPanel settings={studio.settings} status={studio.cameraStatus} poseLoading={studio.poseLoading} poseEnabled={studio.poseEnabled} markers={studio.vision.markers} t={t} update={studio.updateSettings} switchCamera={studio.switchCamera} onTestSound={studio.testSound} onClearData={onClearData} />}
              </div>
            </div>

            {studio.cameraStatus === "ready" && studio.mode === "air" && studio.vision.hands.length < 2 && (
              <div className="global-coach"><Icon name="sparkle" size={16} /><span>{studio.vision.hands.length ? t("oneHand") : t("noHands")}</span><span className="coach-hint-end">{t("landscapeHint")}</span></div>
            )}
            <footer className="workspace-footer"><span>Air Violin Studio <i /> 2.1 browser experience</span><button className="text-button" onClick={() => setPrivacyOpen(true)}><Icon name="shield" size={14} />{t("privacy")}</button></footer>
          </main>
          <nav className="mobile-bottom-nav" aria-label={t("studio")}>
            {NAV.map((item) => <button key={item.id} className={tab === item.id ? "is-active" : ""} onClick={() => selectTab(item.id)} aria-current={tab === item.id ? "page" : undefined}><Icon name={item.icon} size={19} /><span>{t(item.label)}</span></button>)}
          </nav>
        </>
      )}
      {privacyOpen && <PrivacyDialog t={t} onClose={() => setPrivacyOpen(false)} />}
      {toast && <Toast message={toast} onClose={closeToast} t={t} />}
    </div>
  );
}
