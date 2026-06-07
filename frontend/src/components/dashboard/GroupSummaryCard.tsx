"use client";

import { FolderTree } from "lucide-react";
import { GroupSummary } from "@/lib/api";
import { useLocale } from "@/lib/locale";

export function GroupSummaryCard({ group }: { group: GroupSummary }) {
  const { t } = useLocale();

  return (
    <div className="rounded-xl bg-white/5 p-4 ring-1 ring-white/10">
      <div className="mb-2 flex items-center gap-2">
        <FolderTree className="h-4 w-4 text-emerald-400" />
        <h3 className="font-medium text-white">{group.name}</h3>
      </div>
      <p className="text-xs text-white/40">
        {t("dashboard.groups.online", {
          online: group.online_devices,
          total: group.total_devices,
        })}
      </p>
      {group.profile_name && (
        <p className="mt-1 text-xs text-white/30">{group.profile_name}</p>
      )}
      <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
        <Metric label={t("device.moisture")} value={group.avg_moisture} unit="%" />
        <Metric label={t("device.light")} value={group.avg_light} unit="" />
        <Metric label={t("device.uv")} value={group.avg_uv} unit="" />
      </div>
      {group.worst_device && (
        <p className="mt-2 text-xs text-amber-400/80">
          {t("dashboard.groups.worst", {
            name: group.worst_device.name,
            health: Math.round(group.worst_device.health),
          })}
        </p>
      )}
    </div>
  );
}

function Metric({
  label,
  value,
  unit,
}: {
  label: string;
  value: number | null;
  unit: string;
}) {
  return (
    <div className="rounded-lg bg-black/20 px-2 py-1.5">
      <p className="text-white/40">{label}</p>
      <p className="font-semibold tabular-nums text-white">
        {value !== null ? `${value}${unit}` : "—"}
      </p>
    </div>
  );
}

export function GroupSummaryGrid({ groups }: { groups: GroupSummary[] }) {
  const { t } = useLocale();

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <h2 className="mb-4 text-sm font-medium text-white/50">{t("dashboard.groups.title")}</h2>
      {groups.length === 0 ? (
        <p className="text-sm text-white/30">{t("dashboard.groups.empty")}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {groups.map((g) => (
            <GroupSummaryCard key={g.group_id} group={g} />
          ))}
        </div>
      )}
    </div>
  );
}
