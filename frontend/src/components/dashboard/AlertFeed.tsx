"use client";

import { useCallback, useEffect, useState } from "react";
import { Alert, fetchAlerts } from "@/lib/api";
import { translateAlert, useLocale } from "@/lib/locale";

type AlertFilter = "all" | "warning" | "critical";

export function AlertFeed({
  initialAlerts,
  onSelectDevice,
}: {
  initialAlerts: Alert[];
  onSelectDevice?: (id: number) => void;
}) {
  const { t } = useLocale();
  const [filter, setFilter] = useState<AlertFilter>("all");
  const [alerts, setAlerts] = useState<Alert[]>(initialAlerts);
  const [expanded, setExpanded] = useState(false);

  const load = useCallback(async () => {
    try {
      setAlerts(await fetchAlerts(expanded ? 50 : 15));
    } catch {

    }
  }, [expanded]);

  useEffect(() => {
    setAlerts(initialAlerts);
  }, [initialAlerts]);

  useEffect(() => {
    if (expanded) load();
  }, [expanded, load]);

  const filtered = alerts.filter((a) => filter === "all" || a.level === filter);
  const shown = expanded ? filtered : filtered.slice(0, 10);

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-medium text-white/50">{t("dashboard.alerts.title")}</h2>
        <div className="flex gap-1">
          {(["all", "warning", "critical"] as const).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`rounded-lg px-2 py-1 text-xs ${
                filter === f
                  ? "bg-emerald-600 text-white"
                  : "bg-white/5 text-white/50 hover:text-white"
              }`}
            >
              {t(`dashboard.alerts.filter.${f}`)}
            </button>
          ))}
        </div>
      </div>

      {shown.length === 0 ? (
        <p className="text-sm text-white/30">{t("dashboard.alerts.empty")}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {shown.map((a) => (
            <li key={a.id}>
              <button
                type="button"
                onClick={() => a.device_id != null && onSelectDevice?.(a.device_id)}
                className="flex w-full items-start gap-3 rounded-lg bg-white/5 px-3 py-2 text-left text-sm hover:bg-white/10"
              >
                <span
                  className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                    a.level === "critical" ? "bg-red-400" : "bg-amber-400"
                  }`}
                />
                <div className="flex-1">
                  <p className="text-white/80">
                    {a.device_name && (
                      <span className="font-medium text-white">{a.device_name}: </span>
                    )}
                    {translateAlert(t, a)}
                  </p>
                  <p className="text-xs text-white/30">
                    {new Date(a.timestamp).toLocaleString()}
                  </p>
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}

      {!expanded && filtered.length > 10 && (
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="mt-3 text-xs text-emerald-400 hover:underline"
        >
          {t("dashboard.alerts.showMore")}
        </button>
      )}
    </div>
  );
}
