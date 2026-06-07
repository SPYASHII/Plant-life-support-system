"use client";

import { Droplets, Sun, Wifi, WifiOff, Zap } from "lucide-react";
import { DeviceSnapshot } from "@/lib/api";
import { useLocale } from "@/lib/locale";

function healthBorder(health: number | null | undefined, online: boolean | undefined): string {
  if (!online) return "ring-white/10";
  if (health === null || health === undefined) return "ring-amber-500/30";
  if (health >= 80) return "ring-emerald-500/40";
  if (health >= 50) return "ring-amber-500/40";
  return "ring-red-500/40";
}

export function DeviceMiniCard({
  device,
  onClick,
}: {
  device: DeviceSnapshot;
  onClick?: () => void;
}) {
  const { t } = useLocale();
  const online = device.online ?? !device.stale;
  const latest = device.latest;

  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-2xl bg-[var(--card)] p-4 text-left ring-1 transition-colors hover:bg-white/[0.03] ${healthBorder(device.health, online)}`}
    >
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <p className="font-medium text-white">{device.name}</p>
          <p className="text-xs text-white/30">{device.ip_address || "—"}</p>
          {device.group_name && (
            <p className="mt-0.5 text-xs text-white/40">{device.group_name}</p>
          )}
        </div>
        <span className={`flex items-center gap-1 text-xs ${online ? "text-emerald-400" : "text-red-400"}`}>
          {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {online ? t("dashboard.online") : t("dashboard.offline")}
        </span>
      </div>

      {latest && online ? (
        <div className="flex flex-col gap-2">
          <MetricBar
            label={t("device.moisture")}
            value={latest.moisture}
            target={device.target_moisture ?? 30}
            max={100}
            unit="%"
            color="bg-emerald-500"
            targetTitle={t("device.target")}
          />
          <MetricBar
            label={t("device.light")}
            value={latest.light}
            target={device.target_light ?? 300}
            max={Math.max((device.target_light ?? 300) * 2, 2000)}
            unit=" lux"
            color="bg-amber-500"
            targetTitle={t("device.target")}
          />
          <MetricBar
            label={t("device.uv")}
            value={latest.uv}
            target={device.target_uv ?? 3}
            max={15}
            unit=""
            color="bg-violet-500"
            targetTitle={t("device.target")}
          />
        </div>
      ) : (
        <p className="text-sm text-white/30">—</p>
      )}

      <div className="mt-3 flex flex-wrap gap-2 text-xs text-white/50">
        <ActuatorBadge
          active={device.pump_on}
          icon={<Droplets className="h-3 w-3" />}
          label={t("device.pumpState", {
            state: device.pump_on ? t("common.on") : t("common.off"),
          })}
        />
        <ActuatorBadge
          active={device.lamp_on}
          icon={<Sun className="h-3 w-3" />}
          label={`${device.lamp_brightness} lux`}
        />
        <ActuatorBadge
          active={device.uv_lamp_on}
          icon={<Zap className="h-3 w-3" />}
          label={`${Math.round(device.uv_lamp_percent)}%`}
        />
      </div>

      {device.health != null && online && (
        <p className="mt-2 text-xs text-white/40">
          {t("device.health", { value: Math.round(device.health) })}
        </p>
      )}
    </button>
  );
}

function MetricBar({
  label,
  value,
  target,
  max,
  unit,
  color,
  targetTitle,
}: {
  label: string;
  value: number | null;
  target: number;
  max: number;
  unit: string;
  color: string;
  targetTitle: string;
}) {
  const v = value ?? 0;
  const pct = Math.min((v / max) * 100, 100);
  const targetPct = Math.min((target / max) * 100, 100);

  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-white/50">
        <span>{label}</span>
        <span>
          {value !== null ? `${value}${unit}` : "—"}
          <span className="text-white/30"> / {target}{unit}</span>
        </span>
      </div>
      <div className="relative h-1.5 overflow-hidden rounded-full bg-white/10">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
        <div
          className="absolute top-0 h-full w-0.5 bg-white/60"
          style={{ left: `${targetPct}%` }}
          title={targetTitle}
        />
      </div>
    </div>
  );
}

function ActuatorBadge({
  active,
  icon,
  label,
}: {
  active: boolean;
  icon: React.ReactNode;
  label: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 ring-1 ${
        active
          ? "bg-emerald-500/10 text-emerald-300 ring-emerald-500/20"
          : "bg-white/5 text-white/40 ring-white/10"
      }`}
    >
      {icon}
      {label}
    </span>
  );
}

export function DeviceMiniGrid({
  devices,
  onSelectDevice,
}: {
  devices: DeviceSnapshot[];
  onSelectDevice?: (id: number) => void;
}) {
  const { t } = useLocale();

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <h2 className="mb-4 text-sm font-medium text-white/50">{t("dashboard.devices.title")}</h2>
      {devices.length === 0 ? (
        <p className="text-sm text-white/30">{t("dashboard.devices.empty")}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {devices.map((d) => (
            <DeviceMiniCard
              key={d.device_id}
              device={d}
              onClick={() => onSelectDevice?.(d.device_id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
