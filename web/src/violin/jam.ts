export interface JamInvite {
  version: 1;
  kind: "offer" | "answer";
  roomId: string;
  description: { type: "offer" | "answer"; sdp: string };
}

export interface JamPerformancePacket {
  type: "performance";
  active: boolean;
  midi: number | null;
  bowSpeed: number;
  bowDirection: -1 | 0 | 1;
  pressure: number;
}

const ROOM_ID_PATTERN = /^[a-f0-9]{32}$/;
const MAX_SDP_LENGTH = 12_000;
const MAX_LINK_LENGTH = 32_000;

export function isJamInvite(value: unknown): value is JamInvite {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<JamInvite>;
  return candidate.version === 1
    && (candidate.kind === "offer" || candidate.kind === "answer")
    && typeof candidate.roomId === "string"
    && ROOM_ID_PATTERN.test(candidate.roomId)
    && Boolean(candidate.description && typeof candidate.description === "object"
      && candidate.description.type === candidate.kind
      && typeof candidate.description.sdp === "string"
      && candidate.description.sdp.length > 0
      && candidate.description.sdp.length <= MAX_SDP_LENGTH);
}

export function encodeJamInvite(invite: JamInvite): string {
  if (!isJamInvite(invite)) throw new Error("Invalid Air Violin room invitation.");
  const bytes = new TextEncoder().encode(JSON.stringify(invite));
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + 0x8000, bytes.length)));
  }
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
}

export function decodeJamInvite(encoded: string): JamInvite | null {
  if (!encoded || encoded.length > MAX_LINK_LENGTH || !/^[a-zA-Z0-9_-]+$/u.test(encoded)) return null;
  try {
    const base64 = encoded.replaceAll("-", "+").replaceAll("_", "/");
    const binary = atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, "="));
    const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
    const invite: unknown = JSON.parse(new TextDecoder().decode(bytes));
    return isJamInvite(invite) ? invite : null;
  } catch {
    return null;
  }
}

export function createJamLink(baseUrl: string, invite: JamInvite): string {
  const url = new URL(baseUrl);
  url.hash = `airjam=${encodeJamInvite(invite)}`;
  return url.toString();
}

export function parseJamLink(value: string, expectedOrigin?: string): JamInvite | null {
  if (!value || value.length > MAX_LINK_LENGTH) return null;
  try {
    const url = new URL(value, expectedOrigin ?? "https://air-violin.invalid");
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    if (expectedOrigin && url.origin !== expectedOrigin) return null;
    const match = /^#airjam=([a-zA-Z0-9_-]+)$/u.exec(url.hash);
    return match ? decodeJamInvite(match[1]) : null;
  } catch {
    return null;
  }
}

export function isJamPerformancePacket(value: unknown): value is JamPerformancePacket {
  if (!value || typeof value !== "object") return false;
  const packet = value as Partial<JamPerformancePacket>;
  return packet.type === "performance"
    && typeof packet.active === "boolean"
    && (packet.midi === null || (typeof packet.midi === "number" && Number.isFinite(packet.midi) && packet.midi >= 24 && packet.midi <= 108))
    && typeof packet.bowSpeed === "number" && Number.isFinite(packet.bowSpeed) && packet.bowSpeed >= 0 && packet.bowSpeed <= 1
    && (packet.bowDirection === -1 || packet.bowDirection === 0 || packet.bowDirection === 1)
    && typeof packet.pressure === "number" && Number.isFinite(packet.pressure) && packet.pressure >= 0 && packet.pressure <= 1;
}

export function createRoomId(cryptoSource: Pick<Crypto, "getRandomValues"> = crypto): string {
  const bytes = cryptoSource.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}
