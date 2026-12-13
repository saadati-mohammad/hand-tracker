import { useRef } from "react";
import type { PointerEvent } from "react";
import { Icon } from "./Icons";
import { TUNINGS, clamp } from "../violin/geometry";
import { midiName } from "../practice";
import type { StudioSettings } from "../types";

const STRINGS = ["G", "D", "A", "E"] as const;
const COLORS = ["mint", "blue", "violet", "amber"] as const;

export function TouchBoard({ settings, t, onPlay, onStop }: {
  settings: StudioSettings;
  t: (key: string) => string;
  onPlay: (stringIndex: number, position: number) => void;
  onStop: () => void;
}) {
  const activePointer = useRef<number | null>(null);
  const touchTuning = TUNINGS[settings.tuningPreset];
  const update = (index: number, event: PointerEvent<HTMLButtonElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const progress = clamp((event.clientX - rect.left) / Math.max(1, rect.width), 0, 1);
    onPlay(index, progress);
  };
  const release = (event: PointerEvent<HTMLButtonElement>) => {
    if (activePointer.current !== null && event.pointerId !== activePointer.current) return;
    activePointer.current = null;
    onStop();
  };

  return (
    <section className="touch-board-card" aria-label={t("touchModeTitle")}>
      <div className="touch-board-heading">
        <div>
          <p className="eyebrow">{t("touchPlayNote")}</p>
          <h3>{t("touchInstruction")}</h3>
        </div>
        {settings.touchHints && <span className="touch-board-hint"><Icon name="hand" size={15} />{t("stopTouch")}</span>}
      </div>
      <div className="touch-strings" dir="ltr">
        {STRINGS.map((name, index) => (
          <button
            className={`touch-string touch-${COLORS[index]}`}
            key={name}
            type="button"
            onPointerDown={(event) => {
              event.preventDefault();
              activePointer.current = event.pointerId;
              event.currentTarget.setPointerCapture(event.pointerId);
              update(index, event);
            }}
            onPointerMove={(event) => {
              if (activePointer.current === event.pointerId) update(index, event);
            }}
            onPointerUp={release}
            onPointerCancel={release}
            onLostPointerCapture={release}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                onPlay(index, 0.08);
              }
            }}
            onKeyUp={(event) => {
              if (event.key === "Enter" || event.key === " ") onStop();
            }}
            aria-label={`${t("string")} ${name}. ${t("playTouchNote")}: ${midiName(touchTuning[index])}`}
          >
            <span className="touch-string-name">{name}</span>
            <span className="touch-string-line" aria-hidden="true" />
            <span className="touch-string-open-note">{midiName(touchTuning[index])}</span>
            <span className="touch-string-bridge">{t("bridge")}</span>
          </button>
        ))}
      </div>
      {settings.touchHints && <p className="touch-footnote"><Icon name="sparkle" size={15} />{t("touchModeBody")}</p>}
    </section>
  );
}
