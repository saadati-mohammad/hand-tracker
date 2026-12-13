import { useState } from "react";
import { Icon } from "./Icons";
import type { useJam } from "../violin/useJam";

function copyText(value: string): boolean {
  const field = document.createElement("textarea");
  field.value = value;
  field.setAttribute("readonly", "");
  field.style.position = "fixed";
  field.style.opacity = "0";
  document.body.append(field);
  field.select();
  const copied = document.execCommand("copy");
  field.remove();
  return copied;
}

export function JamPanel({ jam, t }: { jam: ReturnType<typeof useJam>; t: (key: string) => string }) {
  const [replyLink, setReplyLink] = useState("");
  const [copyMessage, setCopyMessage] = useState("");
  const [working, setWorking] = useState(false);
  const statusKey: Record<typeof jam.status, string> = {
    idle: "jamIdle",
    creating: "jamCreating",
    "awaiting-reply": "jamAwaitingReply",
    joining: "jamJoining",
    "answer-ready": "jamAnswerReady",
    connected: "jamConnected",
    error: "jamError",
  };

  const copyLink = async (value: string) => {
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(value);
      else if (!copyText(value)) throw new Error("Clipboard unavailable");
      setCopyMessage(t("jamLinkCopied"));
    } catch {
      setCopyMessage(t("jamCopyManual"));
    }
  };

  const shareLink = async (value: string) => {
    try {
      if (navigator.share) await navigator.share({ title: t("jamTitle"), url: value });
      else await copyLink(value);
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) setCopyMessage(t("jamCopyManual"));
    }
  };

  const connectReply = async () => {
    setWorking(true);
    try {
      const connected = await jam.acceptReply(replyLink);
      if (connected) setReplyLink("");
    } finally {
      setWorking(false);
    }
  };

  return (
    <section className="jam-panel" aria-labelledby="jam-title">
      <div className="jam-heading">
        <span className="jam-icon"><Icon name="air" size={20} /></span>
        <div><p className="eyebrow">{t("jamTogether")}</p><h2 id="jam-title">{t("jamTitle")}</h2></div>
        <span className={`jam-status-dot ${jam.status === "connected" ? "is-connected" : ""}`} aria-label={t(statusKey[jam.status])} />
      </div>
      <p className="jam-description">{t("jamDescription")}</p>
      <div className="jam-privacy-note"><Icon name="shield" size={15} /><span>{t("jamPrivacy")}</span></div>
      <p className="jam-network-note"><Icon name="info" size={14} />{t("jamNetworkLimit")}</p>

      <div className="jam-state" role="status">
        <strong>{t(statusKey[jam.status])}</strong>
        {jam.remotePlaying && <span className="jam-remote-note"><i />{t("jamFriendPlaying")}</span>}
      </div>
      {jam.error && <p className="jam-error" role="alert">{jam.error}</p>}
      {copyMessage && <p className="jam-copy-message" role="status">{copyMessage}</p>}

      {jam.status === "idle" && <button className="button button-primary button-small" onClick={() => void jam.createRoom()}><Icon name="play" size={15} />{t("jamCreateRoom")}</button>}
      {jam.status === "creating" && <p className="jam-wait"><span className="loading-spinner loading-spinner-small" />{t("jamCreating")}</p>}

      {jam.role === "host" && jam.inviteLink && <div className="jam-link-block">
        <label htmlFor="jam-invite-link">{t("jamInviteLabel")}</label>
        <textarea id="jam-invite-link" value={jam.inviteLink} readOnly rows={3} onFocus={(event) => event.currentTarget.select()} />
        <div className="jam-actions"><button className="button button-outline button-small" onClick={() => void copyLink(jam.inviteLink)}><Icon name="external" size={14} />{t("jamCopyInvite")}</button><button className="button button-quiet button-small" onClick={() => void shareLink(jam.inviteLink)}><Icon name="arrow" size={14} />{t("jamShareInvite")}</button></div>
      </div>}

      {jam.role === "host" && (jam.status === "awaiting-reply" || jam.status === "joining" || jam.status === "connected") && <div className="jam-link-block">
        <label htmlFor="jam-reply-link">{t("jamReplyLabel")}</label>
        <textarea id="jam-reply-link" value={replyLink} onChange={(event) => setReplyLink(event.currentTarget.value)} rows={2} placeholder={t("jamReplyPlaceholder")} />
        <button className="button button-outline button-small" disabled={!replyLink.trim() || working} onClick={() => void connectReply()}><Icon name="check" size={14} />{working ? t("jamJoining") : t("jamConnectReply")}</button>
      </div>}

      {jam.role === "guest" && jam.responseLink && <div className="jam-link-block">
        <label htmlFor="jam-response-link">{t("jamResponseLabel")}</label>
        <textarea id="jam-response-link" value={jam.responseLink} readOnly rows={3} onFocus={(event) => event.currentTarget.select()} />
        <div className="jam-actions"><button className="button button-outline button-small" onClick={() => void copyLink(jam.responseLink)}><Icon name="external" size={14} />{t("jamCopyReply")}</button><button className="button button-quiet button-small" onClick={() => void shareLink(jam.responseLink)}><Icon name="arrow" size={14} />{t("jamShareReply")}</button></div>
      </div>}

      {(jam.status === "answer-ready" || jam.status === "joining" || jam.status === "connected") && !jam.remoteAudioEnabled && <button className="button button-outline button-small" onClick={() => void jam.enableAudio()}><Icon name="volume" size={14} />{t("jamEnableAudio")}</button>}
      {jam.status !== "idle" && jam.status !== "creating" && <button className="text-button jam-close" onClick={() => { jam.closeRoom(); setReplyLink(""); setCopyMessage(""); }}>{t("jamCloseRoom")}</button>}
    </section>
  );
}
