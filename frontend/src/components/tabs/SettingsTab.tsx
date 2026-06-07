"use client";

import { useCallback, useEffect, useState } from "react";
import { Bell, Globe, KeyRound, Server, TriangleAlert } from "lucide-react";
import { changePassword, fetchSettings, unlinkTelegram, updateSettings } from "@/lib/api";
import { Locale, useLocale } from "@/lib/locale";

export function SettingsTab() {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <LanguageCard />
      <TelegramCard />
      <CriticalAlertsCard />
      <PasswordCard />
      <PortCard />
    </div>
  );
}

function LanguageCard() {
  const { locale, setLocale, t } = useLocale();

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <div className="mb-4 flex items-center gap-2">
        <Globe className="h-5 w-5 text-violet-400" />
        <h2 className="text-sm font-medium text-white/70">{t("settings.language")}</h2>
      </div>
      <div className="flex gap-2">
        {(["en", "uk"] as Locale[]).map((code) => (
          <button
            key={code}
            type="button"
            onClick={() => setLocale(code)}
            className={`flex-1 rounded-xl px-4 py-2 text-sm font-medium transition-colors ${
              locale === code
                ? "bg-violet-600 text-white"
                : "bg-white/5 text-white/60 hover:bg-white/10"
            }`}
          >
            {t(`settings.language.${code}`)}
          </button>
        ))}
      </div>
    </div>
  );
}

function TelegramCard() {
  const { t } = useLocale();
  const [enabled, setEnabled] = useState(false);
  const [linked, setLinked] = useState(false);
  const [pairingCode, setPairingCode] = useState<string | null>(null);
  const [botConfigured, setBotConfigured] = useState(false);
  const [notifyLang, setNotifyLang] = useState<Locale>("en");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const load = useCallback(async () => {
    try {
      const s = await fetchSettings();
      setEnabled(s.telegram_enabled);
      setLinked(s.telegram_linked);
      setPairingCode(s.telegram_pairing_code);
      setBotConfigured(s.telegram_bot_configured);
      setNotifyLang(s.telegram_language === "uk" ? "uk" : "en");
    } catch {

    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!enabled || linked || !botConfigured) return;
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [enabled, linked, botConfigured, load]);

  async function setNotificationLanguage(code: Locale) {
    setNotifyLang(code);
    setBusy(true);
    try {
      await updateSettings({ telegram_language: code });
    } finally {
      setBusy(false);
    }
  }

  async function toggle(next: boolean) {
    setBusy(true);
    try {
      const s = await updateSettings({ telegram_enabled: next });
      setEnabled(s.telegram_enabled);
      setLinked(s.telegram_linked);
      setPairingCode(s.telegram_pairing_code);
      setBotConfigured(s.telegram_bot_configured);
    } finally {
      setBusy(false);
    }
  }

  async function unlink() {
    setBusy(true);
    try {
      const s = await unlinkTelegram();
      setEnabled(s.telegram_enabled);
      setLinked(s.telegram_linked);
      setPairingCode(s.telegram_pairing_code);
    } finally {
      setBusy(false);
    }
  }

  async function copyCode() {
    if (!pairingCode) return;
    await navigator.clipboard.writeText(pairingCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)] lg:col-span-2">
      <div className="mb-4 flex items-center gap-2">
        <Bell className="h-5 w-5 text-sky-400" />
        <h2 className="text-sm font-medium text-white/70">{t("settings.telegram.title")}</h2>
      </div>

      {!botConfigured && (
        <p className="mb-4 rounded-xl bg-amber-500/10 px-4 py-3 text-sm text-amber-300 ring-1 ring-amber-500/20">
          {t("settings.telegram.noToken")}
        </p>
      )}

      <label className="flex cursor-pointer items-center justify-between gap-4">
        <span className="text-sm text-white/80">{t("settings.telegram.enable")}</span>
        <button
          type="button"
          role="switch"
          aria-checked={enabled}
          disabled={busy || !botConfigured}
          onClick={() => toggle(!enabled)}
          className={`relative h-7 w-12 shrink-0 rounded-full transition-colors disabled:opacity-40 ${
            enabled ? "bg-emerald-600" : "bg-white/15"
          }`}
        >
          <span
            className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-transform ${
              enabled ? "left-5" : "left-0.5"
            }`}
          />
        </button>
      </label>

      {botConfigured && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-medium text-white/50">{t("settings.telegram.language")}</p>
          <div className="flex gap-2">
            {(["en", "uk"] as Locale[]).map((code) => (
              <button
                key={code}
                type="button"
                disabled={busy}
                onClick={() => setNotificationLanguage(code)}
                className={`flex-1 rounded-xl px-4 py-2 text-sm font-medium transition-colors disabled:opacity-40 ${
                  notifyLang === code
                    ? "bg-sky-600 text-white"
                    : "bg-white/5 text-white/60 hover:bg-white/10"
                }`}
              >
                {t(`settings.language.${code}`)}
              </button>
            ))}
          </div>
        </div>
      )}

      {enabled && botConfigured && linked && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-emerald-500/10 px-4 py-3 ring-1 ring-emerald-500/20">
          <p className="text-sm text-emerald-300">{t("settings.telegram.linked")}</p>
          <button
            type="button"
            onClick={unlink}
            disabled={busy}
            className="rounded-lg bg-white/5 px-3 py-1.5 text-xs text-white/70 hover:bg-white/10 disabled:opacity-40"
          >
            {t("settings.telegram.unlink")}
          </button>
        </div>
      )}

      {enabled && botConfigured && !linked && pairingCode && (
        <div className="mt-4 rounded-xl bg-white/5 px-4 py-4 ring-1 ring-white/10">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-white/40">
            {t("settings.telegram.pairingTitle")}
          </p>
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <code className="rounded-lg bg-black/30 px-4 py-2 text-2xl font-bold tracking-widest text-white">
              {pairingCode}
            </code>
            <button
              type="button"
              onClick={copyCode}
              className="rounded-lg bg-sky-600 px-3 py-2 text-xs font-medium text-white hover:bg-sky-500"
            >
              {copied ? t("settings.telegram.copied") : t("settings.telegram.copy")}
            </button>
          </div>
          <p className="text-sm text-white/50">{t("settings.telegram.pairingHint")}</p>
          <p className="mt-2 text-xs text-white/30">{t("settings.telegram.waiting")}</p>
        </div>
      )}
    </div>
  );
}

function CriticalAlertsCard() {
  const { t } = useLocale();
  const [logDelay, setLogDelay] = useState(120);
  const [telegramDelay, setTelegramDelay] = useState(120);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchSettings()
      .then((s) => {
        setLogDelay(s.critical_log_cooldown_sec);
        setTelegramDelay(s.critical_telegram_cooldown_sec);
      })
      .catch(() => {});
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      await updateSettings({
        critical_log_cooldown_sec: Math.max(0, Math.floor(logDelay)),
        critical_telegram_cooldown_sec: Math.max(0, Math.floor(telegramDelay)),
      });
      setMsg(t("settings.critical.saved"));
    } catch {
      setMsg(t("settings.critical.failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={submit}
      className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)] lg:col-span-2"
    >
      <div className="mb-4 flex items-center gap-2">
        <TriangleAlert className="h-5 w-5 text-amber-400" />
        <h2 className="text-sm font-medium text-white/70">{t("settings.critical.title")}</h2>
      </div>
      <p className="mb-4 text-xs text-white/40">{t("settings.critical.hint")}</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-white/50">{t("settings.critical.logDelay")}</span>
          <input
            type="number"
            min={0}
            max={86400}
            value={logDelay}
            onChange={(e) => setLogDelay(Number(e.target.value))}
            className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-amber-500/40"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-white/50">
            {t("settings.critical.telegramDelay")}
          </span>
          <input
            type="number"
            min={0}
            max={86400}
            value={telegramDelay}
            onChange={(e) => setTelegramDelay(Number(e.target.value))}
            className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-amber-500/40"
          />
        </label>
      </div>
      {msg && (
        <p className={`mt-3 text-xs ${msg === t("settings.critical.saved") ? "text-emerald-400" : "text-red-400"}`}>
          {msg}
        </p>
      )}
      <button
        type="submit"
        disabled={busy}
        className="mt-4 rounded-xl bg-amber-600 px-4 py-2 text-sm font-medium text-white hover:bg-amber-500 disabled:opacity-40"
      >
        {t("common.save")}
      </button>
    </form>
  );
}

function PasswordCard() {
  const { t } = useLocale();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      await changePassword(current, next);
      setMsg({ ok: true, text: t("settings.password.success") });
      setCurrent("");
      setNext("");
    } catch (err) {
      setMsg({ ok: false, text: err instanceof Error ? err.message : "Failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={submit}
      className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]"
    >
      <div className="mb-4 flex items-center gap-2">
        <KeyRound className="h-5 w-5 text-emerald-400" />
        <h2 className="text-sm font-medium text-white/70">{t("settings.password.title")}</h2>
      </div>
      <div className="flex flex-col gap-3">
        <input
          type="password"
          placeholder={t("settings.password.current")}
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
        />
        <input
          type="password"
          placeholder={t("settings.password.new")}
          value={next}
          onChange={(e) => setNext(e.target.value)}
          className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
        />
        {msg && (
          <p className={`text-xs ${msg.ok ? "text-emerald-400" : "text-red-400"}`}>
            {msg.text}
          </p>
        )}
        <button
          type="submit"
          disabled={busy || !current || !next}
          className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
        >
          {t("settings.password.update")}
        </button>
      </div>
    </form>
  );
}

function PortCard() {
  const { t } = useLocale();
  const [port, setPort] = useState<number>(8000);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchSettings()
      .then((s) => setPort(s.server_port))
      .catch(() => {});
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      await updateSettings({ server_port: port });
      setMsg(t("settings.port.saved"));
    } catch {
      setMsg(t("settings.port.failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={submit}
      className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]"
    >
      <div className="mb-4 flex items-center gap-2">
        <Server className="h-5 w-5 text-sky-400" />
        <h2 className="text-sm font-medium text-white/70">{t("settings.port.title")}</h2>
      </div>
      <div className="flex flex-col gap-3">
        <input
          type="number"
          min={1}
          max={65535}
          value={port}
          onChange={(e) => setPort(Number(e.target.value))}
          className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
        />
        {msg && <p className="text-xs text-amber-400">{msg}</p>}
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-40"
        >
          {t("common.save")}
        </button>
      </div>
    </form>
  );
}
