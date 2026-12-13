import { copy, type CopyKey } from "../i18n";
import type { CameraStatus, StudioMode } from "../violin/useStudio";
import type { Language } from "../types";
import { Icon } from "./Icons";
import { LanguagePicker } from "./LanguagePicker";

export function TopBar({ language, onLanguage, status, mode, onHome, onInstall, installAvailable }: {
  language: Language;
  onLanguage: (language: Language) => void;
  status: CameraStatus;
  mode: StudioMode;
  onHome: () => void;
  onInstall: () => void;
  installAvailable: boolean;
}) {
  const t = (key: CopyKey) => copy(language, key);
  const statusText = status === "ready" ? t("modelReady") : status === "requesting" ? t("connecting") : status === "loading" ? t("loadingModel") : status === "error" ? t("cameraErrorTitle") : mode === "touch" ? t("touchMode") : t("cameraOff");
  return (
    <header className="studio-topbar">
      <div className="studio-topbar-leading">
        <button className="back-home-button" onClick={onHome} aria-label={t("goHome")}><Icon name="arrow-left" size={18} /><span>{t("goHome")}</span></button>
        <span className="topbar-divider" />
        <a className="brand-lockup studio-brand" href="#studio" onClick={(event) => event.preventDefault()}>
          <span className="brand-mark"><Icon name="air" size={20} /></span>
          <span className="brand-copy"><strong>{t("brand")}</strong><small>{t("privatePracticeRoom")}</small></span>
        </a>
      </div>
      <div className="studio-topbar-actions">
        <span className={`status-pill status-${status}`}><i />{statusText}</span>
        {installAvailable && <button className="topbar-icon-button" onClick={onInstall} aria-label={t("install")}><Icon name="phone" size={17} /></button>}
        <LanguagePicker language={language} onLanguage={onLanguage} studio />
      </div>
    </header>
  );
}
