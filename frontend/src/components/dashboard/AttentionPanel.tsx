"use client";

import { AlertTriangle, ChevronRight } from "lucide-react";
import { AttentionItem } from "@/lib/api";
import { useLocale } from "@/lib/locale";

const LEVEL_DOT = {
  critical: "bg-red-400",
  high: "bg-orange-400",
  medium: "bg-amber-400",
  low: "bg-sky-400",
};

export function AttentionPanel({
  items,
  onSelectDevice,
}: {
  items: AttentionItem[];
  onSelectDevice?: (id: number) => void;
}) {
  const { t } = useLocale();

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <h2 className="mb-4 flex items-center gap-2 text-sm font-medium text-white/50">
        <AlertTriangle className="h-4 w-4 text-amber-400" />
        {t("dashboard.attention.title")}
      </h2>
      {items.length === 0 ? (
        <p className="text-sm text-emerald-400/80">{t("dashboard.attention.empty")}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((item) => (
            <li key={`${item.device_id}-${item.reason}`}>
              <button
                type="button"
                onClick={() => onSelectDevice?.(item.device_id)}
                className="flex w-full items-center gap-3 rounded-lg bg-white/5 px-3 py-2 text-left text-sm transition-colors hover:bg-white/10"
              >
                <span
                  className={`h-2 w-2 shrink-0 rounded-full ${LEVEL_DOT[item.level as keyof typeof LEVEL_DOT] ?? "bg-white/40"}`}
                />
                <span className="flex-1 text-white/80">{formatAttention(t, item)}</span>
                <ChevronRight className="h-4 w-4 text-white/30" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function formatAttention(
  t: (key: string, params?: Record<string, string | number>) => string,
  item: AttentionItem
): string {
  const p = { name: item.name, value: item.value ?? 0, target: item.target ?? 0 };
  switch (item.reason) {
    case "offline":
      return t("dashboard.attention.offline", p);
    case "sensor_failure":
      return t("dashboard.attention.sensorFailure", p);
    case "moisture_deviation":
      return t("dashboard.attention.moisture", p);
    case "light_deviation":
      return t("dashboard.attention.light", p);
    case "uv_deviation":
      return t("dashboard.attention.uv", p);
    default:
      return item.name;
  }
}
