import { useCallback, useEffect, useRef, useState } from "react";
import type { AudioControl } from "../types";
import { midiToHz } from "../practice";
import { BowedStringAudio } from "./audio";
import { createJamLink, createRoomId, isJamPerformancePacket, parseJamLink } from "./jam";
import type { JamInvite, JamPerformancePacket } from "./jam";

export type JamStatus = "idle" | "creating" | "awaiting-reply" | "joining" | "answer-ready" | "connected" | "error";
export type JamRole = "host" | "guest" | null;

export interface JamState {
  status: JamStatus;
  role: JamRole;
  roomId: string | null;
  inviteLink: string;
  responseLink: string;
  remotePlaying: boolean;
  remoteAudioEnabled: boolean;
  error: string | null;
}

const INITIAL_STATE: JamState = {
  status: "idle",
  role: null,
  roomId: null,
  inviteLink: "",
  responseLink: "",
  remotePlaying: false,
  remoteAudioEnabled: false,
  error: null,
};

const QUIET_REMOTE_CONTROL: AudioControl = {
  frequency: 440,
  secondaryFrequency: 0,
  active: false,
  bowSpeed: 0,
  bowDirection: 0,
  pressureProxy: 0.45,
  vibratoCents: 0,
  vibratoRate: 5,
  volume: 0.48,
  reverb: 0.14,
};

function waitForIceGathering(peer: RTCPeerConnection, timeoutMs = 7000): Promise<void> {
  if (peer.iceGatheringState === "complete") return Promise.resolve();
  return new Promise((resolve) => {
    let finished = false;
    const done = () => {
      if (finished) return;
      finished = true;
      window.clearTimeout(timer);
      peer.removeEventListener("icegatheringstatechange", onStateChange);
      resolve();
    };
    const onStateChange = () => {
      if (peer.iceGatheringState === "complete") done();
    };
    const timer = window.setTimeout(done, timeoutMs);
    peer.addEventListener("icegatheringstatechange", onStateChange);
  });
}

function descriptionFromPeer(peer: RTCPeerConnection, type: "offer" | "answer"): JamInvite["description"] {
  const description = peer.localDescription;
  if (!description || description.type !== type || !description.sdp) throw new Error("WebRTC could not prepare a room link.");
  return { type, sdp: description.sdp };
}

function connectionOptions(): RTCConfiguration {
  return {
    iceServers: [
      { urls: "stun:stun.l.google.com:19302" },
      { urls: "stun:stun.cloudflare.com:3478" },
    ],
    iceCandidatePoolSize: 1,
  };
}

export function useJam() {
  const [state, setState] = useState<JamState>(INITIAL_STATE);
  const peerRef = useRef<RTCPeerConnection | null>(null);
  const channelRef = useRef<RTCDataChannel | null>(null);
  const roleRef = useRef<JamRole>(null);
  const roomIdRef = useRef<string | null>(null);
  const audioRef = useRef<BowedStringAudio | null>(null);
  const initialInviteRef = useRef<JamInvite | null>(null);

  if (typeof window !== "undefined" && initialInviteRef.current === null) {
    initialInviteRef.current = parseJamLink(window.location.href, window.location.origin);
  }

  const setRemoteControl = useCallback((packet: JamPerformancePacket) => {
    setState((current) => ({ ...current, remotePlaying: packet.active && packet.midi !== null }));
    if (!audioRef.current || !packet.active || packet.midi === null) {
      audioRef.current?.setControl({ ...QUIET_REMOTE_CONTROL });
      return;
    }
    audioRef.current.setControl({
      ...QUIET_REMOTE_CONTROL,
      frequency: midiToHz(packet.midi),
      active: true,
      bowSpeed: packet.bowSpeed,
      bowDirection: packet.bowDirection,
      pressureProxy: packet.pressure,
    });
  }, []);

  const attachDataChannel = useCallback((channel: RTCDataChannel) => {
    channelRef.current = channel;
    channel.binaryType = "arraybuffer";
    channel.onopen = () => setState((current) => ({ ...current, status: "connected", error: null }));
    channel.onclose = () => setState((current) => ({ ...current, remotePlaying: false, status: current.status === "connected" ? "awaiting-reply" : current.status }));
    channel.onerror = () => setState((current) => ({ ...current, error: "The music data channel closed unexpectedly." }));
    channel.onmessage = (event) => {
      if (typeof event.data !== "string" || event.data.length > 512) return;
      try {
        const message: unknown = JSON.parse(event.data);
        if (isJamPerformancePacket(message)) setRemoteControl(message);
      } catch {
        // Ignore malformed peer messages; only bounded note and bow values are accepted.
      }
    };
  }, [setRemoteControl]);

  const closeConnection = useCallback(() => {
    channelRef.current?.close();
    channelRef.current = null;
    peerRef.current?.close();
    peerRef.current = null;
    roleRef.current = null;
    roomIdRef.current = null;
    audioRef.current?.setControl({ ...QUIET_REMOTE_CONTROL });
  }, []);

  const enableAudio = useCallback(async (): Promise<boolean> => {
    if (!audioRef.current) audioRef.current = new BowedStringAudio();
    try {
      await audioRef.current.unlock();
      setState((current) => ({ ...current, remoteAudioEnabled: true, error: null }));
      return true;
    } catch (error) {
      setState((current) => ({ ...current, remoteAudioEnabled: false, error: error instanceof Error ? error.message : String(error) }));
      return false;
    }
  }, []);

  const reportError = useCallback((error: unknown) => {
    closeConnection();
    setState((current) => ({ ...current, status: "error", error: error instanceof Error ? error.message : String(error) }));
  }, [closeConnection]);

  const createRoom = useCallback(async () => {
    closeConnection();
    setState({ ...INITIAL_STATE, status: "creating", role: "host" });
    await enableAudio();
    const roomId = createRoomId();
    try {
      const peer = new RTCPeerConnection(connectionOptions());
      peerRef.current = peer;
      roleRef.current = "host";
      roomIdRef.current = roomId;
      peer.onconnectionstatechange = () => {
        if (peer.connectionState === "connected") setState((current) => ({ ...current, status: "connected", error: null }));
        else if (peer.connectionState === "failed" || peer.connectionState === "disconnected") {
          setState((current) => ({ ...current, status: "error", error: "The peer connection could not reach the other browser. Try another network or recreate the link." }));
        }
      };
      attachDataChannel(peer.createDataChannel("air-violin-music", { ordered: false, maxRetransmits: 0 }));
      const offer = await peer.createOffer();
      await peer.setLocalDescription(offer);
      await waitForIceGathering(peer);
      if (peerRef.current !== peer) return;
      const invite: JamInvite = { version: 1, kind: "offer", roomId, description: descriptionFromPeer(peer, "offer") };
      setState((current) => ({ ...current, status: "awaiting-reply", role: "host", roomId, inviteLink: createJamLink(window.location.href, invite), error: null }));
    } catch (error) {
      reportError(error);
    }
  }, [attachDataChannel, closeConnection, enableAudio, reportError]);

  const answerInvite = useCallback(async (invite: JamInvite) => {
    closeConnection();
    setState({ ...INITIAL_STATE, status: "joining", role: "guest", roomId: invite.roomId });
    const peer = new RTCPeerConnection(connectionOptions());
    peerRef.current = peer;
    roleRef.current = "guest";
    roomIdRef.current = invite.roomId;
    peer.ondatachannel = (event) => attachDataChannel(event.channel);
    peer.onconnectionstatechange = () => {
      if (peer.connectionState === "connected") setState((current) => ({ ...current, status: "connected", error: null }));
      else if (peer.connectionState === "failed" || peer.connectionState === "disconnected") {
        setState((current) => ({ ...current, status: "error", error: "The peer connection could not reach the other browser. Try another network or ask the host for a fresh link." }));
      }
    };
    await peer.setRemoteDescription(invite.description);
    const answer = await peer.createAnswer();
    await peer.setLocalDescription(answer);
    await waitForIceGathering(peer);
    if (peerRef.current !== peer) return;
    const response: JamInvite = { version: 1, kind: "answer", roomId: invite.roomId, description: descriptionFromPeer(peer, "answer") };
    setState((current) => ({
      ...current,
      status: "answer-ready",
      role: "guest",
      roomId: invite.roomId,
      responseLink: createJamLink(window.location.href, response),
      error: null,
    }));
  }, [attachDataChannel, closeConnection]);

  const acceptReply = useCallback(async (link: string): Promise<boolean> => {
    const reply = parseJamLink(link.trim(), window.location.origin);
    const peer = peerRef.current;
    if (!reply || reply.kind !== "answer" || !peer || roleRef.current !== "host" || reply.roomId !== roomIdRef.current) {
      setState((current) => ({ ...current, error: "That reply link does not match this room. Ask your friend to copy the latest response link." }));
      return false;
    }
    try {
      setState((current) => ({ ...current, status: "joining", error: null }));
      await peer.setRemoteDescription(reply.description);
      setState((current) => ({ ...current, status: peer.connectionState === "connected" ? "connected" : "joining", error: null }));
      return true;
    } catch (error) {
      setState((current) => ({ ...current, status: "error", error: error instanceof Error ? error.message : String(error) }));
      return false;
    }
  }, []);

  const send = useCallback((packet: JamPerformancePacket) => {
    const channel = channelRef.current;
    if (!channel || channel.readyState !== "open" || channel.bufferedAmount > 32_768) return;
    try {
      channel.send(JSON.stringify(packet));
    } catch {
      // A peer may close between the ready-state check and send.
    }
  }, []);

  const closeRoom = useCallback(() => {
    closeConnection();
    setState(INITIAL_STATE);
    if (audioRef.current) {
      void audioRef.current.dispose();
      audioRef.current = null;
    }
  }, [closeConnection]);

  useEffect(() => {
    const invite = initialInviteRef.current;
    if (!invite || invite.kind !== "offer") return;
    void answerInvite(invite).catch(reportError);
  }, [answerInvite, reportError]);

  useEffect(() => () => {
    closeConnection();
    void audioRef.current?.dispose();
  }, [closeConnection]);

  return {
    ...state,
    createRoom,
    acceptReply,
    enableAudio,
    send,
    closeRoom,
  };
}
