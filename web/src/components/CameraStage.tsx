import { useEffect, useRef } from "react";
import type { RefObject } from "react";
import type { CameraError, CameraStatus, StudioMode } from "../violin/useStudio";
import type { DetectedHand, StickMarkers } from "../types";
import type { IconName } from "./Icons";
import { Icon } from "./Icons";

const ERROR_COPY: Record<CameraError, "unsupported" | "cameraErrorSecure" | "cameraErrorGeneric" | "cameraErrorBusy" | "visionError"> = {
  unsupported: "unsupported",
  secure: "cameraErrorSecure",
  permission: "cameraErrorGeneric",
  busy: "cameraErrorBusy",
  vision: "visionError",
  unknown: "cameraErrorGeneric",
};

function drawOverlay(canvas: HTMLCanvasElement, video: HTMLVideoElement, hands: DetectedHand[], showLandmarks: boolean, markers: StickMarkers, showMarkers: boolean): void {
  const context = canvas.getContext("2d");
  if (!context) return;
  const rect = canvas.getBoundingClientRect();
  const ratio = Math.max(1, Math.min(window.devicePixelRatio || 1, 2));
  const width = Math.max(1, rect.width);
  const height = Math.max(1, rect.height);
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  if ((!showLandmarks && !showMarkers) || !video.videoWidth || !video.videoHeight) return;

  // Match object-fit: contain so landmark positions stay tied to the entire frame.
  const scale = Math.min(width / video.videoWidth, height / video.videoHeight);
  const shownWidth = video.videoWidth * scale;
  const shownHeight = video.videoHeight * scale;
  const offsetX = (width - shownWidth) / 2;
  const offsetY = (height - shownHeight) / 2;
  // useStudio mirrors the worker's input frame whenever the preview is mirrored.
  // The video is CSS-mirrored by the same amount, so these landmark x values are
  // already in preview coordinates and must not be flipped again here.
  const colorFor = (index: number) => index === 0 ? "#a7f3d0" : "#88c9ff";
  if (showLandmarks) hands.forEach((hand, handIndex) => {
    const points = hand.landmarks;
    if (points.length < 21) return;
    const color = colorFor(handIndex);
    context.lineWidth = Math.max(1.5, Math.min(2.6, width / 250));
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = `${color}bb`;
    context.shadowColor = color;
    context.shadowBlur = 8;
    for (const [start, end] of [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]]) {
      const a = points[start];
      const b = points[end];
      context.beginPath();
      context.moveTo(offsetX + a.x * shownWidth, offsetY + a.y * shownHeight);
      context.lineTo(offsetX + b.x * shownWidth, offsetY + b.y * shownHeight);
      context.stroke();
    }
    context.shadowBlur = 0;
    points.forEach((point, index) => {
      const x = offsetX + point.x * shownWidth;
      const y = offsetY + point.y * shownHeight;
      const tip = [4, 8, 12, 16, 20].includes(index);
      context.beginPath();
      context.arc(x, y, tip ? 4 : 2.1, 0, Math.PI * 2);
      context.fillStyle = tip ? "#f5faf8" : color;
      context.fill();
      if (tip) {
        context.beginPath();
        context.arc(x, y, 6, 0, Math.PI * 2);
        context.strokeStyle = `${color}99`;
        context.lineWidth = 1;
        context.stroke();
      }
    });
  });

  if (showMarkers) {
    const markerStyles: Array<[keyof StickMarkers, string, string]> = [
      ["nut", "#00d9c2", "N"],
      ["bridge", "#8d4dff", "B"],
      ["bowFrog", "#ffb000", "F"],
      ["bowTip", "#ff3f7a", "T"],
    ];
    markerStyles.forEach(([key, color, label]) => {
      const marker = markers[key];
      if (!marker) return;
      const x = offsetX + marker.x * shownWidth;
      const y = offsetY + marker.y * shownHeight;
      const radius = Math.max(7, Math.min(13, width / 45));
      context.beginPath();
      context.arc(x, y, radius, 0, Math.PI * 2);
      context.fillStyle = color;
      context.fill();
      context.lineWidth = 2;
      context.strokeStyle = "#ffffff";
      context.stroke();
      context.fillStyle = "#10131a";
      context.font = `700 ${Math.max(8, radius)}px system-ui`;
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.fillText(label, x, y + 0.5);
    });
  }
}

export function CameraStage({
  videoRef,
  stream,
  hands,
  markers,
  mirror,
  showLandmarks,
  showMarkers,
  mode,
  status,
  error,
  fps,
  t,
  onStart,
  onStop,
  onSwitchTouch,
  onRetry,
}: {
  videoRef: RefObject<HTMLVideoElement | null>;
  stream: MediaStream | null;
  hands: DetectedHand[];
  markers: StickMarkers;
  mirror: boolean;
  showLandmarks: boolean;
  showMarkers: boolean;
  mode: StudioMode;
  status: CameraStatus;
  error: CameraError | null;
  fps: number;
  t: (key: string) => string;
  onStart: () => void;
  onStop: () => void;
  onSwitchTouch: () => void;
  onRetry: () => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handsRef = useRef(hands);
  const markersRef = useRef(markers);
  const paintRef = useRef<() => void>(() => undefined);
  handsRef.current = hands;
  markersRef.current = markers;

  useEffect(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || mode !== "air") {
      paintRef.current = () => undefined;
      return;
    }
    const paint = () => drawOverlay(canvas, video, handsRef.current, showLandmarks, markersRef.current, showMarkers);
    paintRef.current = paint;
    paint();
    const observer = new ResizeObserver(paint);
    observer.observe(canvas);
    video.addEventListener("loadedmetadata", paint);
    return () => {
      observer.disconnect();
      video.removeEventListener("loadedmetadata", paint);
      if (paintRef.current === paint) paintRef.current = () => undefined;
    };
  }, [mode, showLandmarks, showMarkers, stream, videoRef]);

  useEffect(() => {
    paintRef.current();
  }, [hands, markers]);

  const connected = Boolean(stream) && status !== "error";
  const markerCount = Object.values(markers).filter((marker) => marker !== null).length;
  const handLabel = hands.length === 0 ? t("noHands") : hands.length === 1 ? t("oneHand") : t("twoHands");
  const statusLabel = status === "ready" ? t("modelReady") : status === "loading" ? t("loadingModel") : status === "requesting" ? t("connecting") : t("cameraOff");
  const buttonLabel = status === "requesting" || status === "loading" ? t("connecting") : status === "error" ? t("restartCamera") : t("connectCamera");
  const errorText = error ? t(ERROR_COPY[error]) : "";
  const statusIcon: IconName = status === "error" ? "camera-off" : connected ? "camera" : "camera-off";

  return (
    <section className={`camera-card ${mode === "touch" ? "camera-card-touch" : ""}`}>
      <div className="camera-card-header">
        <div className="camera-card-title">
          <span className={`camera-icon-chip ${connected ? "is-connected" : ""}`}><Icon name={mode === "touch" ? "touch" : statusIcon} size={17} /></span>
          <div>
            <p className="eyebrow">{mode === "touch" ? t("touchMode") : t("camera")}</p>
            <h2>{mode === "touch" ? t("touchModeTitle") : status === "ready" ? t("cameraReady") : t("cameraOff")}</h2>
          </div>
        </div>
        <div className="camera-live-tags">
          {mode === "air" && stream && <span className={`live-tag ${status === "ready" ? "is-ready" : ""}`}><i />{statusLabel}</span>}
          {mode === "air" && status === "ready" && <span className="fps-tag">{Math.round(fps)} {t("fps")}</span>}
          {mode === "touch" && <span className="live-tag is-ready"><i />{t("touchMode")}</span>}
        </div>
      </div>

      <div className={`camera-viewport ${mode === "touch" ? "touch-viewport" : ""}`}>
        <div className="camera-grid-glow" aria-hidden="true" />
        {mode === "air" ? (
          <>
            <video
              ref={videoRef}
              className={`camera-video ${stream ? "is-visible" : ""} ${mirror ? "is-mirrored" : ""}`}
              autoPlay
              muted
              playsInline
              aria-label={t("ariaCamera")}
            />
            <canvas ref={canvasRef} className={`camera-overlay ${stream && status === "ready" ? "is-visible" : ""}`} aria-hidden="true" />
            {!stream && (
              <div className="camera-empty-state">
                <div className="camera-orbit" aria-hidden="true"><span /><span /><span /></div>
                <div className="camera-empty-icon"><Icon name="hand" size={24} /></div>
                <p className="eyebrow">{t("privacy")}</p>
                <h3>{t("cameraPlaceholderTitle")}</h3>
                <p>{t("cameraPlaceholderBody")}</p>
                {status === "error" && error && <div className="camera-error-copy" role="alert">{errorText}</div>}
                <div className="camera-empty-actions">
                  <button className="button button-primary button-small" onClick={status === "error" ? onRetry : onStart} disabled={status === "requesting" || status === "loading"}>
                    <Icon name="camera" size={17} />{buttonLabel}
                  </button>
                  <button className="button button-quiet button-small" onClick={onSwitchTouch}><Icon name="touch" size={16} />{t("switchToTouch")}</button>
                </div>
              </div>
            )}
            {stream && status === "loading" && (
              <div className="camera-loading-glass" role="status">
                <span className="loading-spinner" />
                <span>{t("loadingModel")}</span>
              </div>
            )}
            {stream && status === "error" && (
              <div className="camera-error-glass" role="alert">
                <strong>{t("cameraErrorTitle")}</strong>
                <span>{errorText}</span>
                <button className="button button-small button-primary" onClick={onRetry}>{t("restartCamera")}</button>
              </div>
            )}
            {stream && status === "ready" && (
              <div className="camera-overlay-hud">
                <div className="camera-hud-pill"><Icon name="hand" size={15} />{hands.length}/2 {t("hands")}</div>
                <div className="camera-hud-pill camera-hud-feedback"><i className={hands.length === 2 ? "is-good" : ""} />{handLabel}</div>
                {showMarkers && <div className="camera-hud-pill camera-marker-hud"><i className={markerCount === 4 ? "is-good" : ""} />{markerCount}/4 {t("markersFound")}</div>}
              </div>
            )}
          </>
        ) : (
          <div className="touch-stage-copy">
            <span className="touch-stage-mark"><Icon name="touch" size={29} /></span>
            <p className="eyebrow">{t("touchMode")}</p>
            <h3>{t("touchModeTitle")}</h3>
            <p>{t("touchModeBody")}</p>
            <span className="touch-stage-note"><Icon name="shield" size={15} />{t("privacyNote")}</span>
          </div>
        )}
      </div>

      <div className="camera-card-footer">
        <span className="camera-footer-note"><Icon name={mode === "touch" ? "mic-off" : "shield"} size={15} />{mode === "touch" ? t("micNotUsed") : t("privacyNote")}</span>
        {mode === "air" && stream && (
          <button className="text-button text-button-warn" onClick={onStop}><Icon name="stop" size={14} />{t("stopCamera")}</button>
        )}
        {mode === "touch" && (
          <button className="text-button" onClick={onStart}><Icon name="camera" size={14} />{t("switchToAir")}</button>
        )}
      </div>
    </section>
  );
}
