import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import mr from "./mr.json";

const STORAGE_KEY = "pushkar.language";

function loadPersistedLanguage(): string {
  try {
    return localStorage.getItem(STORAGE_KEY) || "mr";
  } catch {
    return "mr";
  }
}

export function persistLanguage(lng: string) {
  try {
    localStorage.setItem(STORAGE_KEY, lng);
  } catch {
    /* private-mode / storage blocked — language just won't persist */
  }
}

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    mr: { translation: mr },
  },
  lng: loadPersistedLanguage(),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

i18n.on("languageChanged", persistLanguage);

export default i18n;
