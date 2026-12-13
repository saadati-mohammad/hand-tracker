import { describe, expect, it } from "vitest";
import { createJamLink, createRoomId, decodeJamInvite, encodeJamInvite, isJamPerformancePacket, parseJamLink } from "./jam";
import type { JamInvite } from "./jam";

const offer: JamInvite = {
  version: 1,
  kind: "offer",
  roomId: "0123456789abcdef0123456789abcdef",
  description: { type: "offer", sdp: "v=0\r\no=- local offer" },
};

describe("private WebRTC room links", () => {
  it("round-trips an offer in a URL fragment and binds parsing to the app origin", () => {
    const link = createJamLink("https://air-violin.example/studio", offer);
    expect(parseJamLink(link, "https://air-violin.example")).toEqual(offer);
    expect(parseJamLink(link, "https://attacker.example")).toBeNull();
    expect(new URL(link).pathname).toBe("/studio");
    expect(new URL(link).hash.startsWith("#airjam=")).toBe(true);
  });

  it("rejects malformed or oversized invitations and matches offer/reply types", () => {
    expect(decodeJamInvite("%%%bad%%%" )).toBeNull();
    expect(decodeJamInvite("a".repeat(32_001))).toBeNull();
    expect(parseJamLink("javascript:alert(1)#airjam=foo")).toBeNull();
    expect(() => encodeJamInvite({ ...offer, description: { ...offer.description, type: "answer" } })).toThrow();
  });

  it("creates high-entropy room identifiers and validates only bounded music data", () => {
    expect(createRoomId()).toMatch(/^[a-f0-9]{32}$/u);
    expect(isJamPerformancePacket({ type: "performance", active: true, midi: 69, bowSpeed: 0.5, bowDirection: -1, pressure: 0.4 })).toBe(true);
    expect(isJamPerformancePacket({ type: "performance", active: true, midi: 700, bowSpeed: 0.5, bowDirection: -1, pressure: 0.4 })).toBe(false);
    expect(isJamPerformancePacket({ type: "performance", active: true, midi: 69, bowSpeed: 2, bowDirection: 9, pressure: 0.4 })).toBe(false);
  });
});
