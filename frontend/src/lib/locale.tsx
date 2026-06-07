"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import en from "@/locales/en.json";
import uk from "@/locales/uk.json";
import { fetchSettings, updateSettings } from "@/lib/api";

export type Locale = "en" | "uk";

const LOCALE_KEY = "sap_locale";
const MESSAGES: Record<Locale, Record<string, string>> = { en, uk };

interface LocaleContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

function interpolate(template: string, params?: Record<string, string | number>): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_, key: string) =>
    params[key] !== undefined ? String(params[key]) : `{${key}}`
  );
}

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    const stored = window.localStorage.getItem(LOCALE_KEY) as Locale | null;
    if (stored === "en" || stored === "uk") {
      setLocaleState(stored);
    }
    fetchSettings()
      .then((s) => {
        if (s.ui_language === "en" || s.ui_language === "uk") {
          setLocaleState(s.ui_language);
          window.localStorage.setItem(LOCALE_KEY, s.ui_language);
        }
      })
      .catch(() => {});
  }, []);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    window.localStorage.setItem(LOCALE_KEY, next);
    updateSettings({ ui_language: next }).catch(() => {});
  }, []);

  const t = useCallback(
    (key: string, params?: Record<string, string | number>) => {
      const table = MESSAGES[locale];
      const fallback = MESSAGES.en;
      const template = table[key] ?? fallback[key] ?? key;
      return interpolate(template, params);
    },
    [locale]
  );

  const value = useMemo(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useLocale() {
  const ctx = useContext(LocaleContext);
  if (!ctx) throw new Error("useLocale must be used within LocaleProvider");
  return ctx;
}

export function translateAlert(
  t: (key: string, params?: Record<string, string | number>) => string,
  alert: {
    message: string;
    message_key?: string | null;
    message_params?: Record<string, unknown> | null;
  }
): string {
  if (alert.message_key) {
    const params: Record<string, string | number> = {};
    if (alert.message_params) {
      for (const [k, v] of Object.entries(alert.message_params)) {
        if (v !== null && v !== undefined) params[k] = String(v);
      }
    }
    const translated = t(`alerts.${alert.message_key}`, params);
    if (translated !== `alerts.${alert.message_key}`) return translated;
  }
  return alert.message;
}
