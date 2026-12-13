import { useState } from "react";
import type { CalibrationAnchor, CalibrationProfile, StickMarkers } from "../types";
import { calibrationQuality } from "../violin/geometry";
import { Icon } from "./Icons";

const STEPS: Array<{ id: CalibrationAnchor; title: string; body: string; number: string; label: "anchorNutTitle" | "anchorNutBody" | "anchorBridgeTitle" | "anchorBridgeBody" | "anchorBowStartTitle" | "anchorBowStartBody" | "anchorBowEndTitle" | "anchorBowEndBody" }> = [
  { id: "nut", title: "anchorNutTitle", body: "anchorNutBody", number: "01", label: "anchorNutTitle" },
  { id: "bridge", title: "anchorBridgeTitle", body: "anchorBridgeBody", number: "02", label: "anchorBridgeTitle" },
  { id: "bow-start", title: "anchorBowStartTitle", body: "anchorBowStartBody", number: "03", label: "anchorBowStartTitle" },
  { id: "bow-end", title: "anchorBowEndTitle", body: "anchorBowEndBody", number: "04", label: "anchorBowEndTitle" },
];

function captured(profile: CalibrationProfile, anchor: CalibrationAnchor): boolean {
  if (anchor === "nut") return profile.instrumentNut !== null;
  if (anchor === "bridge") return profile.instrumentBridge !== null;
  if (anchor === "bow-start") return profile.bowStart !== null;
  return profile.bowEnd !== null;
}

export function CalibrationPanel({ profile, ready, cameraReady, stickAssist, markers, t, onCapture, onClear }: {
  profile: CalibrationProfile;
  ready: boolean;
  cameraReady: boolean;
  stickAssist: boolean;
  markers: StickMarkers;
  t: (key: string) => string;
  onCapture: (anchor: CalibrationAnchor) => "captured" | "need-hand" | "need-marker" | "too-close";
  onClear: () => void;
}) {
  const completeCount = STEPS.filter((step) => captured(profile, step.id)).length;
  const [error, setError] = useState<string | null>(null);
  const [lastCaptured, setLastCaptured] = useState<CalibrationAnchor | null>(null);
  const [busy, setBusy] = useState<CalibrationAnchor | null>(null);
  const percent = (completeCount / STEPS.length) * 100;
  return (
    <section className="calibration-panel panel-section">
      <div className="panel-section-heading">
        <div><p className="eyebrow">{t("personalSetup")}</p><h1>{t("calibrationTitle")}</h1><p>{t("calibrationSubtitle")}</p></div>
        <span className="panel-heading-icon"><Icon name="calibrate" size={20} /></span>
      </div>
      <div className={`calibration-status-card ${ready ? "is-complete" : ""}`}>
        <div className="calibration-status-row"><span className="calibration-status-icon"><Icon name={ready ? "check" : "target"} size={17} /></span><div><strong>{ready ? t("calibrationReady") : t("calibrationProgress")}</strong><small>{ready ? `${Math.round(calibrationQuality(profile) * 100)}% ${t("mappingQuality")}` : t("calibrationPartial")}</small></div><b>{completeCount}/4</b></div>
        <div className="calibration-progress"><span style={{ width: `${percent}%` }} /></div>
      </div>
      {stickAssist && <div className="marker-calibration-guide"><p>{t("stickMarkerInstructions")}</p><p>{t("stickFallback")}</p><a className="marker-print-link" href="/stick-markers.svg" target="_blank" rel="noreferrer"><Icon name="external" size={15} />{t("printMarkers")}</a></div>}
      <div className="calibration-steps">
        {STEPS.map((step, index) => {
          const isCaptured = captured(profile, step.id);
          const isNext = !isCaptured && STEPS.slice(0, index).every((item) => captured(profile, item.id));
          const titleKey = step.title;
          const bodyKey = step.body;
          const markerTarget = {
            nut: ["nut", "markerNut"],
            bridge: ["bridge", "markerBridge"],
            "bow-start": ["bowFrog", "markerBowFrog"],
            "bow-end": ["bowTip", "markerBowTip"],
          }[step.id] as [keyof StickMarkers, string];
          const marker = markers[markerTarget[0]];
          return (
            <article className={`calibration-step ${isCaptured ? "is-captured" : ""} ${isNext ? "is-next" : ""}`} key={step.id}>
              <span className="calibration-step-number">{isCaptured ? <Icon name="check" size={16} /> : step.number}</span>
              <div className="calibration-step-copy"><strong>{t(titleKey)}</strong><p>{stickAssist ? t("stickCalibrationBody") : t(bodyKey)}</p>{stickAssist && <small className={`marker-step-status ${marker ? "is-found" : ""}`}><i className={`marker-quality-dot marker-${markerTarget[0]}`} />{t(marker ? "markerFound" : "markerLooking")} · {t(markerTarget[1])}{marker ? ` · ${Math.round(marker.confidence * 100)}%` : ""}</small>}</div>
              <button className={`calibration-capture ${isCaptured ? "is-captured" : ""}`} disabled={!cameraReady || busy === step.id} onClick={() => {
                setError(null);
                setBusy(step.id);
                const result = onCapture(step.id);
                setBusy(null);
                if (result === "captured") setLastCaptured(step.id);
                else setError(result === "too-close" ? t("anchorTooClose") : result === "need-marker" ? t("markerMissing") : t(cameraReady ? "needHand" : "notReady"));
              }}>
                {isCaptured ? <Icon name="refresh" size={15} /> : <Icon name="target" size={15} />}
                {isCaptured ? t("recapture") : t("capturePoint")}
              </button>
            </article>
          );
        })}
      </div>
      {error && <p className="calibration-error" role="alert"><Icon name="hand" size={16} />{error}</p>}
      {lastCaptured && !error && <p className="calibration-success" role="status"><Icon name="check" size={16} />{t("captured")}</p>}
      {!cameraReady && <p className="calibration-offline-note"><Icon name="camera-off" size={15} />{t("notReady")}</p>}
      <div className="calibration-footer"><p>{t("saveCalibration")}</p><button className="text-button text-button-warn" onClick={() => { onClear(); setError(null); setLastCaptured(null); }}>{t("clearCalibration")}</button></div>
    </section>
  );
}
