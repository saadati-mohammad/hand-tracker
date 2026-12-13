import { useState } from "react";
import type { CSSProperties } from "react";
import type { CameraFacing, StickMarkers, StudioSettings } from "../types";
import type { CameraStatus } from "../violin/useStudio";
import { Icon } from "./Icons";

export function RangeSetting({ label, value, min, max, step, valueLabel, onChange, color = "mint" }: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  valueLabel: string;
  onChange: (value: number) => void;
  color?: string;
}) {
  const percent = ((value - min) / (max - min)) * 100;
  return (
    <label className="range-setting">
      <span className="range-label-row"><span>{label}</span><output>{valueLabel}</output></span>
      <input type="range" min={min} max={max} step={step} value={value} style={{ "--range-progress": `${percent}%`, "--range-color": `var(--${color})` } as CSSProperties} onChange={(event) => onChange(Number(event.currentTarget.value))} aria-label={label} />
    </label>
  );
}

function ToggleSetting({ label, description, checked, onChange }: { label: string; description?: string; checked: boolean; onChange: (value: boolean) => void }) {
  return (
    <label className="toggle-setting">
      <span className="toggle-copy"><strong>{label}</strong>{description && <small>{description}</small>}</span>
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.currentTarget.checked)} />
      <span className="toggle-switch" aria-hidden="true"><i /></span>
    </label>
  );
}

export function SettingsPanel({ settings, status, poseLoading, poseEnabled, markers, t, update, switchCamera, onTestSound, onClearData }: {
  settings: StudioSettings;
  status: CameraStatus;
  poseLoading: boolean;
  poseEnabled: boolean;
  markers: StickMarkers;
  t: (key: string) => string;
  update: (patch: Partial<StudioSettings>) => void;
  switchCamera: (facing: CameraFacing) => void;
  onTestSound: () => void;
  onClearData: () => void;
}) {
  const [confirmErase, setConfirmErase] = useState(false);
  return (
    <section className="settings-panel panel-section">
      <div className="panel-section-heading">
        <div><p className="eyebrow">{t("preferences")}</p><h1>{t("editSettings")}</h1><p>{t("settingsIntro")}</p></div>
        <span className="panel-heading-icon"><Icon name="settings" size={19} /></span>
      </div>
      <div className="settings-grid">
        <div className="settings-card">
          <div className="settings-card-heading"><span className="settings-icon"><Icon name="hand" size={18} /></span><div><strong>{t("handedness")}</strong><small>{t("personalSetup")}</small></div></div>
          <div className="choice-row" role="group" aria-label={t("handedness")}>
            <button className={`choice-button ${settings.handedness === "right" ? "is-selected" : ""}`} onClick={() => update({ handedness: "right" })}><span className="choice-hand">R</span>{t("rightHanded")}{settings.handedness === "right" && <Icon name="check" size={15} />}</button>
            <button className={`choice-button ${settings.handedness === "left" ? "is-selected" : ""}`} onClick={() => update({ handedness: "left" })}><span className="choice-hand">L</span>{t("leftHanded")}{settings.handedness === "left" && <Icon name="check" size={15} />}</button>
          </div>
          <div className="settings-divider" />
          <ToggleSetting label={t("cameraMirror")} description={t("mirrorDescription")} checked={settings.mirror} onChange={(value) => update({ mirror: value })} />
          <div className="camera-select-row">
            <span><strong>{t("cameraFacing")}</strong><small>{status === "ready" ? t("changeLens") : t("chooseLens")}</small></span>
            <select aria-label={t("cameraFacing")} value={settings.cameraFacing} onChange={(event) => switchCamera(event.currentTarget.value as CameraFacing)}>
              <option value="user">{t("frontCamera")}</option><option value="environment">{t("rearCamera")}</option>
            </select>
          </div>
        </div>

        <div className="settings-card">
          <div className="settings-card-heading"><span className="settings-icon settings-icon-lilac"><Icon name="music" size={18} /></span><div><strong>{t("sound")}</strong><small>{t("toneHint")}</small></div></div>
          <RangeSetting label={t("volume")} value={settings.volume} min={0} max={1} step={0.01} valueLabel={`${Math.round(settings.volume * 100)}%`} onChange={(volume) => update({ volume })} />
          <RangeSetting label={t("reverb")} value={settings.reverb} min={0} max={0.8} step={0.01} valueLabel={`${Math.round(settings.reverb * 100)}%`} onChange={(reverb) => update({ reverb })} color="lavender" />
          <RangeSetting label={t("masterTuning")} value={settings.tuningCents} min={-100} max={100} step={1} valueLabel={`${settings.tuningCents > 0 ? "+" : ""}${settings.tuningCents}¢`} onChange={(tuningCents) => update({ tuningCents })} color="amber" />
          <div className="select-setting"><label htmlFor="tuning-select">{t("tuning")}</label><select id="tuning-select" value={settings.tuningPreset} onChange={(event) => update({ tuningPreset: event.currentTarget.value as StudioSettings["tuningPreset"] })}><option value="standard">{t("standardTuning")}</option><option value="down">{t("downTuning")}</option><option value="eb-flat">{t("ebTuning")}</option></select></div>
          <div className="select-setting"><label htmlFor="tone-preset">{t("tonePreset")}</label><select id="tone-preset" value={settings.tonePreset} onChange={(event) => update({ tonePreset: event.currentTarget.value as StudioSettings["tonePreset"] })}><option value="concert">{t("toneConcert")}</option><option value="warm">{t("toneWarm")}</option><option value="bright">{t("toneBright")}</option><option value="folk">{t("toneFolk")}</option></select></div>
          <button className="button button-outline sound-test-button" onClick={onTestSound}><Icon name="wave" size={16} />{t("soundTest")}</button>
        </div>

        <div className="settings-card">
          <div className="settings-card-heading"><span className="settings-icon settings-icon-blue"><Icon name="target" size={18} /></span><div><strong>{t("tracking")}</strong><small>{t("trackingHint")}</small></div></div>
          <RangeSetting label={t("sensitivity")} value={settings.sensitivity} min={0} max={1} step={0.01} valueLabel={`${Math.round(settings.sensitivity * 100)}%`} onChange={(sensitivity) => update({ sensitivity })} />
          <div className="settings-divider" />
          <ToggleSetting label={t("poseAssist")} description={t("poseDescription")} checked={settings.poseAssist} onChange={(poseAssist) => update({ poseAssist })} />
          <div className="settings-divider" />
          <div className="select-setting tracking-mode-setting"><label htmlFor="tracking-mode">{t("trackingMode")}</label><select id="tracking-mode" value={settings.trackingMode} onChange={(event) => update({ trackingMode: event.currentTarget.value as StudioSettings["trackingMode"] })}><option value="hands">{t("trackingHands")}</option><option value="sticks">{t("trackingSticks")}</option><option value="hybrid">{t("trackingHybrid")}</option></select></div>
          <p className="settings-hint">{t(settings.trackingMode === "hands" ? "trackingHandsDescription" : settings.trackingMode === "sticks" ? "trackingSticksDescription" : "trackingHybridDescription")}</p>
          {settings.trackingMode !== "hands" && <div className="marker-quality-list" aria-label={t("trackingMode")}>
            {([ ["nut", "markerNut"], ["bridge", "markerBridge"], ["bowFrog", "markerBowFrog"], ["bowTip", "markerBowTip"] ] as const).map(([key, label]) => {
              const marker = markers[key];
              return <div className="marker-quality-row" key={key}><span className={`marker-quality-dot marker-${key}`} /><span>{t(label)}</span><strong>{marker ? `${Math.round(marker.confidence * 100)}%` : t("markerLooking")}</strong></div>;
            })}
            <p>{t("stickFallback")}</p>
            <a className="marker-print-link" href="/stick-markers.svg" target="_blank" rel="noreferrer"><Icon name="external" size={15} />{t("printMarkers")}</a>
          </div>}
          {poseLoading && <p className="pose-note"><span className="loading-spinner loading-spinner-small" />{t("poseLoading")}</p>}
          {!poseLoading && <p className="pose-note"><Icon name={poseEnabled ? "check" : "hand"} size={15} />{poseEnabled ? t("poseOn") : t("poseOff")}</p>}
          <ToggleSetting label={t("showLandmarks")} checked={settings.showLandmarks} onChange={(showLandmarks) => update({ showLandmarks })} />
          <ToggleSetting label={t("touchHints")} description={t("touchHintsDescription")} checked={settings.touchHints} onChange={(touchHints) => update({ touchHints })} />
        </div>

        <div className="settings-card privacy-settings-card">
          <div className="settings-card-heading"><span className="settings-icon settings-icon-mint"><Icon name="shield" size={18} /></span><div><strong>{t("privacy")}</strong><small>{t("privacyData")}</small></div></div>
          <div className="privacy-list">
            <span><Icon name="camera" size={16} />{t("sourceNotice")}</span>
            <span><Icon name="mic-off" size={16} />{t("micNotUsed")}</span>
            <span><Icon name="lock" size={16} />{t("storageNotice")}</span>
          </div>
          {!confirmErase ? (
            <button className="button button-danger-quiet" onClick={() => setConfirmErase(true)}><Icon name="refresh" size={15} />{t("eraseData")}</button>
          ) : (
            <div className="erase-confirm" role="group"><span>{t("erasePrompt")}</span><button className="button button-danger" onClick={() => { onClearData(); setConfirmErase(false); }}>{t("clear")}</button><button className="button button-quiet" onClick={() => setConfirmErase(false)}>{t("close")}</button></div>
          )}
        </div>
      </div>
    </section>
  );
}
