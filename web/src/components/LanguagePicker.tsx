import type { Language } from "../types";
import { copy } from "../i18n";
import { Icon } from "./Icons";

export function LanguagePicker({ language, onLanguage, studio = false }: {
  language: Language;
  onLanguage: (language: Language) => void;
  studio?: boolean;
}) {
  return (
    <label className={`language-switch language-picker ${studio ? "language-switch-studio" : ""}`}>
      <Icon name="globe" size={16} />
      <select
        className="language-picker-select"
        aria-label={copy(language, "languageMenu")}
        value={language}
        onChange={(event) => onLanguage(event.currentTarget.value as Language)}
      >
        <option value="fa">{copy(language, "languagePersian")}</option>
        <option value="en">{copy(language, "languageEnglish")}</option>
        <option value="es">{copy(language, "languageSpanish")}</option>
        <option value="fr">{copy(language, "languageFrench")}</option>
        <option value="ar">{copy(language, "languageArabic")}</option>
      </select>
    </label>
  );
}
