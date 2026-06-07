"use client";

import { Activity, Droplets, Sun, Wifi, WifiOff, Zap } from "lucide-react";
import { ActuatorSummary, DashboardSummary } from "@/lib/api";
import { useLocale } from "@/lib/locale";

const STATUS_STYLES = {
  healthy: "bg-emerald-500/15 text-emerald-400 ring-emerald-500/30",
  attention: "bg-amber-500/15 text-amber-400 ring-amber-500/30",
  critical: "bg-red-500/15 text-red-400 ring-red-500/30",
};

export function StatusHero({
  data,
  liveConnected,
  sparkline,
}: {
  data: DashboardSummary;
  liveConnected: boolean;
  sparkline?: number[];
}) {
  const { t } = useLocale();
  const statusKey = `dashboard.status.${data.status_level}` as const;
  const act = data.actuator_summary;

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <div className="relative flex h-20 w-20 items-center justify-center rounded-full bg-emerald-500/10 ring-2 ring-emerald-500/30">
            <span className="text-2xl font-bold tabular-nums text-white">
              {Math.round(data.health_score)}
            </span>
          </div>
          <div>
            <p className="text-sm text-white/50">{t("dashboard.healthScore")}</p>
            <span
              className={`mt-1 inline-flex rounded-full px-3 py-1 text-xs font-semibold ring-1 ${STATUS_STYLES[data.status_level]}`}
            >
              {t(statusKey)}
            </span>
            {liveConnected && (
              <p className="mt-1 text-xs text-emerald-400/70">{t("nav.live")}</p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <MiniKpi
            icon={<Wifi className="h-4 w-4 text-emerald-400" />}
            label={t("dashboard.online")}
            value={data.online_devices}
          />
          <MiniKpi
            icon={<WifiOff className="h-4 w-4 text-red-400" />}
            label={t("dashboard.offline")}
            value={data.offline_devices}
          />
          <MiniKpi
            icon={<Droplets className="h-4 w-4 text-sky-400" />}
            label={t("dashboard.avgMoisture")}
            value={data.avg_moisture}
            unit="%"
            sparkline={sparkline}
          />
          <MiniKpi
            icon={<Sun className="h-4 w-4 text-amber-400" />}
            label={t("dashboard.avgLight")}
            value={data.avg_light}
            unit=" lux"
          />
        </div>
      </div>

      <ActuatorStrip act={act} />
    </div>
  );
}

function MiniKpi({
  icon,
  label,
  value,
  unit = "",
  sparkline,
}: {
  icon: React.ReactNode;
  label: string;
  value: number | null;
  unit?: string;
  sparkline?: number[];
}) {
  return (
    <div className="rounded-xl bg-white/5 px-3 py-2">
      <div className="mb-1 flex items-center gap-1.5 text-white/40">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <p className="text-lg font-semibold tabular-nums text-white">
        {value !== null ? (
          <>
            {value}
            <span className="text-sm font-normal text-white/40">{unit}</span>
          </>
        ) : (
          <span className="text-white/30">—</span>
        )}
      </p>
      {sparkline && sparkline.length > 1 && (
        <svg viewBox="0 0 80 20" className="mt-1 h-5 w-full text-emerald-400/70">
          <polyline
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            points={sparkline
              .map((v, i) => {
                const x = (i / (sparkline.length - 1)) * 80;
                const max = Math.max(...sparkline, 1);
                const min = Math.min(...sparkline, 0);
                const y = 18 - ((v - min) / (max - min || 1)) * 16;
                return `${x},${y}`;
              })
              .join(" ")}
          />
        </svg>
      )}
    </div>
  );
}

function ActuatorStrip({ act }: { act: ActuatorSummary }) {
  const { t } = useLocale();
  const total = act.pumps_on + act.lamps_on + act.uv_lamps_on;
  if (total === 0) return null;

  return (
    <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-white/5 pt-4 text-sm text-white/60">
      <Activity className="h-4 w-4 text-emerald-400" />
      <span>{t("dashboard.actuators")}:</span>
      {act.pumps_on > 0 && (
        <span className="rounded-full bg-sky-500/10 px-2 py-0.5 text-sky-300">
          {t("dashboard.actuators.pumps", { count: act.pumps_on })}
        </span>
      )}
      {act.lamps_on > 0 && (
        <span className="rounded-full bg-amber-500/10 px-2 py-0.5 text-amber-300">
          {t("dashboard.actuators.lamps", { count: act.lamps_on })}
        </span>
      )}
      {act.uv_lamps_on > 0 && (
        <span className="rounded-full bg-violet-500/10 px-2 py-0.5 text-violet-300">
          {t("dashboard.actuators.uv", { count: act.uv_lamps_on })}
        </span>
      )}
    </div>
  );
}

export function StatCards({ data }: { data: DashboardSummary }) {
  const { t } = useLocale();
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <StatCard label={t("dashboard.totalDevices")} value={data.total_devices} />
      <StatCard label={t("dashboard.online")} value={data.online_devices} accent="text-emerald-400" />
      <StatCard label={t("dashboard.offline")} value={data.offline_devices} accent="text-red-400" />
      <StatCard
        label={t("dashboard.recentAlerts")}
        value={data.recent_alerts.length}
        accent="text-amber-400"
      />
    </div>
  );
}

function StatCard({
  label,
  value,
  accent = "text-white",
}: {
  label: string;
  value: number;
  accent?: string;
}) {
  return (
    <div className="rounded-2xl bg-[var(--card)] p-4 ring-1 ring-[var(--card-border)]">
      <p className="text-sm text-white/50">{label}</p>
      <p className={`mt-1 text-2xl font-bold tabular-nums ${accent}`}>{value}</p>
    </div>
  );
}

export function AvgCards({ data }: { data: DashboardSummary }) {
  const { t } = useLocale();
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <AvgCard label={t("dashboard.avgMoisture")} value={data.avg_moisture} unit="%" icon={<Droplets className="h-5 w-5 text-emerald-400" />} />
      <AvgCard label={t("dashboard.avgLight")} value={data.avg_light} unit=" lux" icon={<Sun className="h-5 w-5 text-amber-400" />} />
      <AvgCard label={t("dashboard.avgUv")} value={data.avg_uv} unit="" icon={<Zap className="h-5 w-5 text-violet-400" />} />
    </div>
  );
}

function AvgCard({
  label,
  value,
  unit,
  icon,
}: {
  label: string;
  value: number | null;
  unit: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-2xl bg-[var(--card)] p-4 ring-1 ring-[var(--card-border)]">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-sm text-white/50">{label}</span>
        {icon}
      </div>
      <p className="text-2xl font-bold tabular-nums text-white">
        {value !== null ? (
          <>
            {value}
            <span className="text-base font-normal text-white/40">{unit}</span>
          </>
        ) : (
          <span className="text-white/30">—</span>
        )}
      </p>
    </div>
  );
}
