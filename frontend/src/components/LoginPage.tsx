"use client";

import { useState } from "react";
import { Leaf, Loader2, Lock, User } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";
import { useLocale } from "@/lib/locale";

export function LoginPage() {
  const { login } = useAuth();
  const { t } = useLocale();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(username, password);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? t("login.error.invalid")
          : t("login.error.network")
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm rounded-2xl bg-[var(--card)] p-8 ring-1 ring-[var(--card-border)]">
        <div className="mb-6 flex flex-col items-center gap-3 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-plant-600/20 ring-1 ring-plant-500/30">
            <Leaf className="h-7 w-7 text-plant-500" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">{t("login.title")}</h1>
            <p className="text-sm text-emerald-200/50">{t("login.subtitle")}</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <Field icon={<User className="h-4 w-4" />}>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder={t("login.username")}
              autoComplete="username"
              className="w-full bg-transparent text-sm text-white outline-none placeholder:text-white/30"
            />
          </Field>
          <Field icon={<Lock className="h-4 w-4" />}>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t("login.password")}
              autoComplete="current-password"
              className="w-full bg-transparent text-sm text-white outline-none placeholder:text-white/30"
            />
          </Field>

          {error && <p className="text-xs text-red-400">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="mt-2 inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-500 disabled:opacity-50"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {t("login.submit")}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-white/25">{t("login.hint")}</p>
      </div>
    </main>
  );
}

function Field({ icon, children }: { icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3 rounded-xl bg-white/5 px-3 py-2.5 ring-1 ring-white/10 focus-within:ring-emerald-500/40">
      <span className="text-white/40">{icon}</span>
      {children}
    </div>
  );
}
