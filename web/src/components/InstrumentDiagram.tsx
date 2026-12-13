import { clamp, VIOLIN_STRINGS } from "../violin/geometry";
import type { PerformanceState, StudioSettings } from "../types";
import { TUNINGS } from "../violin/geometry";

const COLORS = ["#a8d8ff", "#d7b6ff", "#f3cb88", "#a7f3d0"];

export function InstrumentDiagram({ performance, settings, t }: {
  performance: PerformanceState;
  settings: StudioSettings;
  t: (key: string) => string;
}) {
  const tuning = TUNINGS[settings.tuningPreset];
  const activeIndex = VIOLIN_STRINGS.indexOf(performance.stringName as typeof VIOLIN_STRINGS[number]);
  const midiProgress = performance.midi !== null && activeIndex >= 0
    ? clamp((performance.midi - tuning[activeIndex]) / 36, 0, 1)
    : 0.34;
  const markerX = 116 + midiProgress * 390;
  return (
    <div className="instrument-card" aria-label={t("fourStrings")}>
      <div className="instrument-card-heading">
        <div>
          <span className="eyebrow">{t("fingerboard")}</span>
          <h3>{t("fingerboardHeadline")}</h3>
        </div>
        <span className="instrument-glow-dot" aria-hidden="true" />
      </div>
      <svg className="instrument-diagram" viewBox="0 0 600 176" role="img" aria-label={t("virtualFingerboardAria")}>
        <defs>
          <linearGradient id="neck" x1="0" x2="1" y1="0" y2="1">
            <stop stopColor="#252735" />
            <stop offset="1" stopColor="#151820" />
          </linearGradient>
          <linearGradient id="stringGlow" x1="0" x2="1">
            <stop stopColor="#a7f3d0" stopOpacity=".15" />
            <stop offset=".58" stopColor="#a7f3d0" stopOpacity=".92" />
            <stop offset="1" stopColor="#a7f3d0" stopOpacity=".18" />
          </linearGradient>
          <filter id="softGlow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
        </defs>
        <rect x="30" y="20" width="540" height="136" rx="27" fill="url(#neck)" stroke="#353946" />
        <rect x="91" y="29" width="24" height="118" rx="7" fill="#e5c18a" opacity=".95" />
        <path d="M533 28v120" stroke="#e5c18a" strokeWidth="7" strokeLinecap="round" opacity=".84" />
        {[0, 1, 2, 3].map((index) => {
          const y = 48 + index * 27;
          const active = index === activeIndex && performance.playing;
          return (
            <g key={VIOLIN_STRINGS[index]}>
              <text x="58" y={y + 4} textAnchor="middle" fill={active ? COLORS[index] : "#8b91a0"} fontSize="13" fontFamily="inherit" fontWeight="700">{VIOLIN_STRINGS[index]}</text>
              <path d={`M119 ${y}H528`} stroke={active ? COLORS[index] : "#707684"} strokeWidth={active ? 2.6 : 1.35} opacity={active ? 1 : 0.56} />
              {active && <path d={`M119 ${y}H528`} stroke="url(#stringGlow)" strokeWidth="12" opacity=".26" filter="url(#softGlow)" />}
              {[0, 1, 2, 3, 4].map((fret) => (
                <path key={fret} d={`M${162 + fret * 54} ${y - 5}v10`} stroke="#444a58" strokeWidth="1" opacity=".48" />
              ))}
              {active && (
                <g filter="url(#softGlow)">
                  <circle cx={markerX} cy={y} r="12" fill={COLORS[index]} fillOpacity=".2" />
                  <circle cx={markerX} cy={y} r="5.5" fill={COLORS[index]} stroke="#fff" strokeWidth="1.5" />
                </g>
              )}
            </g>
          );
        })}
        <path d="M119 39v108M528 39v108" stroke="#fff" strokeOpacity=".12" />
        <path d="M54 20h20M54 156h20" stroke="#fff" strokeOpacity=".18" strokeWidth="2" />
      </svg>
      <div className="instrument-key">
        <span><i className="key-dot key-nut" />{t("nut")}</span>
        <span className="key-middle">{t("movePitch")}</span>
        <span><i className="key-dot key-bridge" />{t("bridge")}</span>
      </div>
    </div>
  );
}
