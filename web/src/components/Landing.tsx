import { copy, type CopyKey } from "../i18n";
import type { Language } from "../types";
import { Icon } from "./Icons";

function HeroArtwork({ t }: { t: (key: CopyKey) => string }) {
  return (
    <div className="hero-artwork" aria-hidden="true">
      <div className="hero-art-grain" />
      <div className="hero-orbit orbit-one" />
      <div className="hero-orbit orbit-two" />
      <div className="hero-art-label hero-label-top"><span className="mini-signal" />{t("mediaPipeOnDevice")}</div>
      <svg className="hero-violin-svg" viewBox="0 0 560 520" fill="none">
        <defs>
          <linearGradient id="heroWood" x1="130" y1="55" x2="420" y2="476" gradientUnits="userSpaceOnUse">
            <stop stopColor="#f0d39b" />
            <stop offset=".46" stopColor="#bb9464" />
            <stop offset="1" stopColor="#815e45" />
          </linearGradient>
          <linearGradient id="heroNeck" x1="284" y1="90" x2="314" y2="415" gradientUnits="userSpaceOnUse">
            <stop stopColor="#33424a" />
            <stop offset="1" stopColor="#121e28" />
          </linearGradient>
          <linearGradient id="heroString" x1="207" y1="40" x2="340" y2="474" gradientUnits="userSpaceOnUse">
            <stop stopColor="#f4e8c8" stopOpacity=".88" />
            <stop offset="1" stopColor="#a7f3d0" stopOpacity=".6" />
          </linearGradient>
          <filter id="heroBlur" x="-100" y="-100" width="760" height="720" filterUnits="userSpaceOnUse">
            <feGaussianBlur stdDeviation="24" />
          </filter>
        </defs>
        <ellipse cx="295" cy="282" rx="151" ry="211" fill="#a7f3d0" fillOpacity=".14" filter="url(#heroBlur)" />
        <path d="M239 67c-18-21-15-47 7-59 15-8 34-6 45 8l21 26-51 53-22-28Z" fill="#b99568" stroke="#eed7aa" strokeOpacity=".46" strokeWidth="2" />
        <path d="M267 106 320 54l27 28-53 54-27-30Z" fill="#b99568" stroke="#eed7aa" strokeOpacity=".4" strokeWidth="2" />
        <path d="M289 125 339 75l52 57-54 53-48-60Z" fill="url(#heroNeck)" stroke="#d4b77f" strokeOpacity=".55" strokeWidth="2" />
        <path d="M319 158 363 114" stroke="#a7f3d0" strokeWidth="2" strokeOpacity=".7" />
        <path d="M342 184 395 132" stroke="#a7f3d0" strokeWidth="2" strokeOpacity=".55" />
        <path d="M291 171c-32-8-71 13-82 47-10 30 2 57 20 74-27 29-40 83-24 127 15 42 47 66 91 66 45 0 79-24 94-67 16-44 3-96-24-126 20-19 29-47 19-76-11-33-46-53-81-45l-4 1-9-8-10 8Z" fill="url(#heroWood)" stroke="#f4deaf" strokeOpacity=".7" strokeWidth="2.5" />
        <path d="M213 236c-26-17-65-4-69 27-3 24 19 38 39 31 20-6 28-22 38-46 12 21 21 40 42 46 21 6 42-8 39-31-4-31-43-44-69-27" stroke="#101720" strokeWidth="8" strokeLinecap="round" />
        <path d="M302 236c-26-17-65-4-69 27-3 24 19 38 39 31 20-6 28-22 38-46 12 21 21 40 42 46 21 6 42-8 39-31-4-31-43-44-69-27" stroke="#101720" strokeWidth="8" strokeLinecap="round" />
        <path d="M252 273c-20 54-28 99-28 171m52-167c-10 64-13 117-13 174m31-177c10 65 15 118 17 172m12-179c26 58 37 111 42 159" stroke="url(#heroString)" strokeWidth="2.1" />
        <path d="M230 366c33-17 77-18 111-4l17 58c-42-11-82-10-125 4l-3-58Z" fill="#e8d7b5" fillOpacity=".7" />
        <path d="M220 371c39-18 86-20 128-3m-123 37c39-15 79-17 118-7" stroke="#15212b" strokeWidth="3" />
        <path d="M399 166c24-8 45-2 60 15m-67-2c24-8 45-2 60 15m-66-2c24-8 45-2 60 15" stroke="#a7f3d0" strokeOpacity=".38" strokeWidth="2" strokeLinecap="round" />
        <path d="M145 127c43-34 84-53 124-61m-109 94c32-25 62-40 93-47" stroke="#88c9ff" strokeOpacity=".44" strokeWidth="2" strokeLinecap="round" />
        <circle cx="209" cy="205" r="5" fill="#a7f3d0" />
        <circle cx="385" cy="171" r="5" fill="#88c9ff" />
        <circle cx="260" cy="420" r="7" fill="#f4d296" />
        <path d="M172 140 239 195m211-15-64 33m-173 201 63 7" stroke="#f4e8c8" strokeWidth="1.2" strokeDasharray="3 8" strokeOpacity=".58" />
      </svg>
      <div className="hero-art-label hero-label-bottom"><Icon name="wave" size={15} /><span>{t("stringsAndHarmonics")}</span></div>
      <div className="hero-art-note"><span className="note-pulse" />A4 <small>440 Hz</small></div>
      <span className="art-corner corner-tl" />
      <span className="art-corner corner-br" />
    </div>
  );
}

function copyKey(language: Language, key: CopyKey): string {
  return copy(language, key);
}

export function Landing({
  language,
  onLanguage,
  onStartCamera,
  onStartTouch,
  onPrivacy,
  installAvailable,
  onInstall,
}: {
  language: Language;
  onLanguage: (language: Language) => void;
  onStartCamera: () => void;
  onStartTouch: () => void;
  onPrivacy: () => void;
  installAvailable: boolean;
  onInstall: () => void;
}) {
  const t = (key: CopyKey) => copyKey(language, key);
  return (
    <div className="landing-page">
      <header className="site-header">
        <a className="brand-lockup" href="#top" aria-label={t("brand")}>
          <span className="brand-mark"><Icon name="air" size={23} /></span>
          <span className="brand-copy"><strong>{t("brand")}</strong><small>{t("playSpace")}</small></span>
        </a>
        <nav className="site-navigation" aria-label={t("menu")}>
          <a href="#how-it-works">{t("howItWorks")}</a>
          <button className="nav-link" onClick={onPrivacy}><Icon name="shield" size={16} />{t("privacy")}</button>
        </nav>
        <div className="site-actions">
          <button className="language-switch" onClick={() => onLanguage(language === "fa" ? "en" : "fa")} aria-label={language === "fa" ? t("switchToEnglish") : t("switchToPersian")}>
            <Icon name="globe" size={16} />{t("language")}
          </button>
          {installAvailable && <button className="button button-outline button-small install-top" onClick={onInstall}><Icon name="phone" size={15} />{t("install")}</button>}
          <button className="button button-outline button-small header-start" onClick={onStartCamera}>{t("studio")}<Icon name="arrow" size={16} /></button>
        </div>
      </header>

      <main id="top">
        <section className="hero-section">
          <div className="hero-copy">
            <div className="hero-eyebrow"><span className="eyebrow-bar" />{t("heroEyebrow")}</div>
            <h1>{t("heroLineOne")}<br /><em>{t("heroLineTwo")}</em></h1>
            <p className="hero-intro">{t("heroBody")}</p>
            <div className="hero-actions">
              <button className="button button-primary button-large" onClick={onStartCamera}>
                <span className="button-icon"><Icon name="play" size={18} /></span>{t("startPlaying")}<Icon name="arrow" size={18} />
              </button>
              <button className="button button-secondary button-large" onClick={onStartTouch}><Icon name="touch" size={18} />{t("touchPlay")}</button>
            </div>
            <div className="hero-microcopy"><Icon name="shield" size={15} />{t("privateLabel")}</div>
            <div className="hero-proof-row">
              <span><Icon name="hand" size={16} />{t("onDevice")}</span>
              <i />
              <span><Icon name="sparkle" size={16} />{t("noInstall")}</span>
              <i />
              <span><Icon name="music" size={16} />{t("fourStrings")}</span>
            </div>
          </div>
          <HeroArtwork t={t} />
          <div className="hero-scroll-cue"><span className="scroll-line" />{t("howItWorks")}</div>
        </section>

        <section className="manifesto-section" id="how-it-works">
          <div className="section-heading">
            <p className="eyebrow">{t("builtLocally")}</p>
            <h2>{t("madeFor")}<br /><em>{t("madeForEmphasis")}</em></h2>
            <p>{t("madeForBody")}</p>
          </div>
          <div className="steps-grid">
            {([
              ["01", "camera", "stepOneTitle", "stepOneBody"],
              ["02", "hand", "stepTwoTitle", "stepTwoBody"],
              ["03", "music", "stepThreeTitle", "stepThreeBody"],
            ] as const).map(([number, icon, title, body]) => (
              <article className="step-card" key={number}>
                <div className="step-card-top"><span className="step-number">{number}</span><Icon name={icon} size={21} /></div>
                <h3>{t(title)}</h3>
                <p>{t(body)}</p>
                <span className="step-line" />
              </article>
            ))}
          </div>
        </section>

        <section className="privacy-section">
          <div className="privacy-orb" aria-hidden="true"><Icon name="shield" size={35} /></div>
          <div className="privacy-copy">
            <p className="eyebrow">{t("privacy")}</p>
            <h2>{t("builtLocally")}</h2>
            <p>{t("builtLocallyBody")}</p>
          </div>
          <div className="privacy-stamps">
            <span><Icon name="camera" size={16} />{t("sourceNotice")}</span>
            <span><Icon name="mic-off" size={16} />{t("micNotUsed")}</span>
          </div>
          <button className="button button-primary" onClick={onStartCamera}>{t("launchStudio")}<Icon name="arrow" size={17} /></button>
        </section>
      </main>
      <footer className="site-footer">
        <a className="brand-lockup brand-lockup-small" href="#top"><span className="brand-mark"><Icon name="air" size={19} /></span><span className="brand-copy"><strong>{t("brandShort")}</strong></span></a>
        <p>{t("footerMade")}</p>
        <span>{t("webStudioVersion")}</span>
      </footer>
    </div>
  );
}
