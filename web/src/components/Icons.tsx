import type { ReactNode } from "react";

export type IconName =
  | "air" | "arrow" | "arrow-left" | "arrow-right" | "sparkle" | "shield" | "camera"
  | "settings" | "music" | "practice" | "calibrate" | "volume" | "volume-off" | "touch"
  | "check" | "globe" | "wave" | "mic-off" | "rotate" | "home" | "note" | "metronome"
  | "target" | "refresh" | "chevron" | "hand" | "lock" | "phone" | "laptop" | "play"
  | "stop" | "close" | "sun" | "sparkles" | "clock" | "chart" | "camera-off" | "external" | "info";

const glyphs: Record<IconName, ReactNode> = {
  air: <><path d="M4 8h10a3 3 0 1 0-3-3"/><path d="M3 12h14a3 3 0 1 1-3 3"/><path d="M5 16h4"/></>,
  arrow: <><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></>,
  "arrow-left": <><path d="M19 12H5"/><path d="m11 18-6-6 6-6"/></>,
  "arrow-right": <><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></>,
  sparkle: <><path d="m12 3 1.5 5.5L19 10l-5.5 1.5L12 17l-1.5-5.5L5 10l5.5-1.5L12 3Z"/><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z"/></>,
  shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/></>,
  camera: <><path d="M14 4h-4l-1.5 2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-3.5L14 4Z"/><circle cx="12" cy="12.5" r="3.2"/></>,
  settings: <><circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.8-.7a8 8 0 0 1-1.5.9l-.3 1.9h-2.8l-.3-1.9a8 8 0 0 1-1.5-.9l-1.8.7-1.4-2.4 1.5-1.1a8 8 0 0 1 0-1.8l-1.5-1.1 1.4-2.4 1.8.7a8 8 0 0 1 1.5-.9l.3-1.9h2.8l.3 1.9a8 8 0 0 1 1.5.9l1.8-.7 1.4 2.4-1.5 1.1a8 8 0 0 1 0 1.8Z" transform="translate(-1 -1)"/></>,
  music: <><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></>,
  practice: <><path d="m9 18 6-6-6-6"/><path d="M4 4v16"/><path d="M20 4v16"/></>,
  calibrate: <><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/></>,
  volume: <><path d="M11 5 6 9H3v6h3l5 4V5Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18 5a9 9 0 0 1 0 14"/></>,
  "volume-off": <><path d="M11 5 6 9H3v6h3l5 4V5Z"/><path d="m17 9 5 6m0-6-5 6"/></>,
  touch: <><path d="M8 11V5a2 2 0 1 1 4 0v5-2a2 2 0 1 1 4 0v2a2 2 0 1 1 4 0v5c0 4-2 7-6 7h-1c-2 0-4-1-5-3l-3-4a2 2 0 0 1 3-2l2 2"/></>,
  check: <><path d="m5 12 4 4L19 6"/></>,
  globe: <><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15 15 0 0 1 0 20"/><path d="M12 2a15 15 0 0 0 0 20"/></>,
  wave: <><path d="M2 12h3l3-8 4 16 3-8h7"/></>,
  "mic-off": <><path d="m2 2 20 20"/><path d="M9 9v3a3 3 0 0 0 5.1 2.1"/><path d="M15 9V5a3 3 0 0 0-5.7-1.3"/><path d="M19 10v2a7 7 0 0 1-12 4.9"/><path d="M5 10v2c0 .6.1 1.2.2 1.7M12 19v3m-4 0h8"/></>,
  rotate: <><path d="M3 12a9 9 0 0 1 15.4-6.4L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15.4 6.4L3 16"/><path d="M3 21v-5h5"/></>,
  home: <><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-6h-4v6H4a1 1 0 0 1-1-1V10Z"/></>,
  note: <><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/><path d="M14 5v10"/></>,
  metronome: <><path d="M12 4 4 20h16L12 4Z"/><path d="m12 12 5-4"/><circle cx="12" cy="12" r="1"/></>,
  target: <><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></>,
  refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.5 9A7 7 0 0 1 18 6l2 2M4 16l2 2a7 7 0 0 0 12.5-3"/></>,
  chevron: <path d="m9 18 6-6-6-6"/>,
  hand: <><path d="M8 11V5a2 2 0 1 1 4 0v5-2a2 2 0 1 1 4 0v2-1a2 2 0 1 1 4 0v5c0 4-2 7-6 7h-1c-2 0-4-1-5-3l-3-4a2 2 0 0 1 3-2l2 2"/></>,
  lock: <><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/><path d="M12 14v3"/></>,
  phone: <><rect x="5" y="2" width="14" height="20" rx="2"/><path d="M11 18h2"/></>,
  laptop: <><rect x="4" y="4" width="16" height="12" rx="2"/><path d="M2 20h20l-2-4H4l-2 4Z"/></>,
  play: <path d="m8 5 12 7-12 7V5Z"/>,
  stop: <rect x="6" y="6" width="12" height="12" rx="2"/>,
  close: <><path d="m18 6-12 12M6 6l12 12"/></>,
  sun: <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></>,
  sparkles: <><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Z"/><path d="m19 15 .7 2.3L22 18l-2.3.7L19 21l-.7-2.3L16 18l2.3-.7L19 15Z"/></>,
  clock: <><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></>,
  chart: <><path d="M3 3v18h18"/><path d="m7 14 4-4 4 3 6-7"/></>,
  "camera-off": <><path d="m2 2 20 20"/><path d="M10 6h4l1.5 2H19a2 2 0 0 1 2 2v5M5 8h3"/><path d="M3 10v7a2 2 0 0 0 2 2h11"/><path d="M10 12.5a3.5 3.5 0 0 1 4.9 4.9"/></>,
  external: <><path d="M14 3h7v7"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></>,
  info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/></>,
};

export function Icon({ name, size = 20, className }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {glyphs[name]}
    </svg>
  );
}
