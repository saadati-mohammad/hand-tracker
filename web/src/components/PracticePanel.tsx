import type { PracticeProgress } from "../practice";
import { EXERCISES, midiName, practiceTarget } from "../practice";
import { Icon } from "./Icons";
import { RangeSetting } from "./SettingsPanel";
import type { Language } from "../types";
import { copy } from "../i18n";

export function PracticePanel({ progress, language, currentNote, onChange }: {
  progress: PracticeProgress;
  language: Language;
  currentNote: string;
  onChange: (progress: PracticeProgress) => void;
}) {
  const t = (key: Parameters<typeof copy>[1]) => copy(language, key);
  const target = practiceTarget(progress);
  const accuracy = progress.attempts ? Math.round((progress.hits / progress.attempts) * 100) : 0;
  const targetIndex = progress.exercise.midiNotes.length ? progress.targetIndex : 0;
  return (
    <section className="practice-panel panel-section">
      <div className="panel-section-heading">
        <div><p className="eyebrow">{t("practiceEyebrow")}</p><h1>{t("practiceTitle")}</h1><p>{t("practiceSubtitle")}</p></div>
        <span className="panel-heading-icon"><Icon name="practice" size={20} /></span>
      </div>
      <div className="exercise-picker" role="group" aria-label={t("exercise")}>
        {EXERCISES.map((exercise, index) => (
          <button className={`exercise-chip ${exercise.key === progress.exercise.key ? "is-selected" : ""}`} key={exercise.key} onClick={() => onChange({ ...progress, exercise, targetIndex: 0, attempts: 0, hits: 0, bestCentsError: null, repeatStart: null, repeatEnd: null })}>
            <span className="exercise-chip-num">{String(index + 1).padStart(2, "0")}</span>{t(exercise.titleKey)}
          </button>
        ))}
      </div>
      {progress.exercise.midiNotes.length > 0 && <div className="practice-loop-controls" role="group" aria-label={t("repeatSection")}>
        <span>{progress.repeatStart === null ? t("followWholeSong") : `${t("repeatSection")}: ${progress.repeatStart + 1}–${progress.repeatEnd}`}</span>
        <button className={progress.repeatStart !== null ? "is-selected" : ""} onClick={() => {
          const count = Math.min(4, progress.exercise.midiNotes.length);
          const start = Math.max(0, Math.min(progress.targetIndex, progress.exercise.midiNotes.length - count));
          const targetIndex = Math.max(start, Math.min(progress.targetIndex, start + count - 1));
          onChange({ ...progress, targetIndex, repeatStart: start, repeatEnd: start + count });
        }}>{t("repeatPhrase")}</button>
        <button disabled={progress.repeatStart === null} onClick={() => onChange({ ...progress, repeatStart: null, repeatEnd: null, targetIndex: 0 })}>{t("repeatWholeSong")}</button>
      </div>}
      <div className="practice-target-card">
        <div className="practice-target-orbit" aria-hidden="true" />
        <div className="practice-target-label"><span className="live-dot" />{target === null ? t("targetFree") : t("targetNote")}</div>
        <div className={`practice-note ${target === null ? "is-free" : ""}`}>{target === null ? "∞" : midiName(target)}</div>
        <p>{target === null ? t("exerciseFreeDescription") : `${t("exercise")} · ${t(progress.exercise.titleKey)}`}</p>
        <div className="practice-current"><span>{t("nowPlaying")}</span><strong>{currentNote === "— —" ? t("awaitingNote") : currentNote}</strong></div>
        {progress.exercise.midiNotes.length > 0 && <div className="scale-progress" aria-label={`${t("progress")}: ${targetIndex + 1} / ${progress.exercise.midiNotes.length}`}>
          {progress.exercise.midiNotes.map((note, index) => <i className={`${index < progress.hits ? "is-hit" : ""} ${index === targetIndex ? "is-current" : ""} ${progress.repeatStart !== null && progress.repeatEnd !== null && index >= progress.repeatStart && index < progress.repeatEnd ? "is-loop" : ""}`} key={`${note}-${index}`} />)}
        </div>}
      </div>
      <div className="practice-metrics">
        <div><span>{t("accuracy")}</span><strong>{progress.attempts ? `${accuracy}%` : "—"}</strong></div>
        <div><span>{t("attempts")}</span><strong>{progress.attempts}</strong></div>
        <div><span>{t("progress")}</span><strong>{progress.hits}</strong></div>
      </div>
      <div className="practice-controls-card">
        <div className="practice-tempo-row">
          <div className="tempo-title"><span className="settings-icon settings-icon-lilac"><Icon name="metronome" size={17} /></span><div><strong>{t("tempo")}</strong><small>{progress.bpm} {t("bpm")}</small></div></div>
          <div className="tempo-buttons"><button aria-label={t("decreaseTempo")} onClick={() => onChange({ ...progress, bpm: Math.max(40, progress.bpm - 4) })}>−</button><button aria-label={t("increaseTempo")} onClick={() => onChange({ ...progress, bpm: Math.min(180, progress.bpm + 4) })}>+</button></div>
        </div>
        <div className="practice-control-divider" />
        <label className="practice-metronome-toggle"><span><strong>{t("metronome")}</strong><small>{t("metronomeRange")}</small></span><input type="checkbox" checked={progress.metronome} onChange={(event) => onChange({ ...progress, metronome: event.currentTarget.checked })} /><span className="toggle-switch" aria-hidden="true"><i /></span></label>
        <RangeSetting label={t("tempo")} value={progress.bpm} min={40} max={180} step={1} valueLabel={`${progress.bpm} ${t("bpm")}`} onChange={(bpm) => onChange({ ...progress, bpm })} color="lavender" />
      </div>
      <button className="button button-quiet practice-reset" onClick={() => onChange({ ...progress, targetIndex: 0, hits: 0, attempts: 0, bestCentsError: null, repeatStart: null, repeatEnd: null })}><Icon name="refresh" size={16} />{t("startOver")}</button>
    </section>
  );
}
