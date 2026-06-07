"use client";

import { useCallback, useState } from "react";
import {
  Cpu,
  LayoutDashboard,
  Leaf,
  LogOut,
  Settings as SettingsIcon,
  Sprout,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { LoginPage } from "@/components/LoginPage";
import { usePlantWebSocket } from "@/hooks/usePlantWebSocket";
import { DashboardTab } from "@/components/tabs/DashboardTab";
import { DevicesTab } from "@/components/tabs/DevicesTab";
import { ProfilesTab } from "@/components/tabs/ProfilesTab";
import { SettingsTab } from "@/components/tabs/SettingsTab";
import { LocaleProvider, useLocale } from "@/lib/locale";

type TabId = "dashboard" | "devices" | "profiles" | "settings";

function AppShell() {
  const { username, logout } = useAuth();
  const live = usePlantWebSocket();
  const { t } = useLocale();
  const [tab, setTab] = useState<TabId>("dashboard");
  const [selectedDeviceId, setSelectedDeviceId] = useState<number | null>(null);

  const TABS: { id: TabId; label: string; icon: React.ReactNode }[] = [
    { id: "dashboard", label: t("nav.dashboard"), icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "devices", label: t("nav.devices"), icon: <Cpu className="h-4 w-4" /> },
    { id: "profiles", label: t("nav.profiles"), icon: <Sprout className="h-4 w-4" /> },
    { id: "settings", label: t("nav.settings"), icon: <SettingsIcon className="h-4 w-4" /> },
  ];

  const navigateToDevice = useCallback((deviceId: number) => {
    setSelectedDeviceId(deviceId);
    setTab("devices");
  }, []);

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <header className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-plant-600/20 ring-1 ring-plant-500/30">
            <Leaf className="h-6 w-6 text-plant-500" />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
              {t("app.title")}
            </h1>
            <p className="text-sm text-emerald-200/50">{t("app.subtitle")}</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <span
            className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium ring-1 ${
              live.connected
                ? "bg-emerald-500/10 text-emerald-400 ring-emerald-500/30"
                : "bg-red-500/10 text-red-400 ring-red-500/30"
            }`}
          >
            {live.connected ? (
              <Wifi className="h-3.5 w-3.5" />
            ) : (
              <WifiOff className="h-3.5 w-3.5" />
            )}
            {live.connected ? t("nav.live") : t("nav.offline")}
          </span>
          <span className="text-sm text-white/50">{username}</span>
          <button
            onClick={logout}
            className="inline-flex items-center gap-2 rounded-xl bg-white/5 px-3 py-1.5 text-sm text-white/70 ring-1 ring-white/10 hover:bg-white/10"
          >
            <LogOut className="h-4 w-4" /> {t("nav.logout")}
          </button>
        </div>
      </header>

      <nav className="mb-6 flex gap-1 rounded-xl bg-[var(--card)] p-1 ring-1 ring-[var(--card-border)]">
        {TABS.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              tab === item.id
                ? "bg-emerald-600 text-white"
                : "text-white/50 hover:bg-white/5 hover:text-white"
            }`}
          >
            {item.icon}
            <span className="hidden sm:inline">{item.label}</span>
          </button>
        ))}
      </nav>

      {tab === "dashboard" && (
        <DashboardTab live={live} onNavigateToDevice={navigateToDevice} />
      )}
      {tab === "devices" && (
        <DevicesTab
          live={live}
          initialSelectedId={selectedDeviceId}
          onClearInitialSelection={() => setSelectedDeviceId(null)}
        />
      )}
      {tab === "profiles" && <ProfilesTab />}
      {tab === "settings" && <SettingsTab />}

      <footer className="mt-10 border-t border-white/5 pt-6 text-center text-xs text-white/20">
        {t("app.footer")}
      </footer>
    </main>
  );
}

export default function Home() {
  const { ready, username } = useAuth();

  return (
    <LocaleProvider>
      {!ready ? (
        <main className="flex min-h-screen items-center justify-center">
          <LoadingScreen />
        </main>
      ) : !username ? (
        <LoginPage />
      ) : (
        <AppShell />
      )}
    </LocaleProvider>
  );
}

function LoadingScreen() {
  const { t } = useLocale();
  return <p className="text-sm text-white/40">{t("common.loading")}</p>;
}
