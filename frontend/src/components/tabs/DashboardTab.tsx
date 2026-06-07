"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  DashboardSummary,
  DeviceSnapshot,
  SensorPoint,
  fetchDashboard,
  fetchDashboardHistory,
} from "@/lib/api";
import { LiveState } from "@/hooks/usePlantWebSocket";
import { useLocale } from "@/lib/locale";
import { AttentionPanel } from "@/components/dashboard/AttentionPanel";
import { AlertFeed } from "@/components/dashboard/AlertFeed";
import { DeviceMiniGrid } from "@/components/dashboard/DeviceMiniCard";
import { FleetChart } from "@/components/dashboard/FleetChart";
import { GroupSummaryGrid } from "@/components/dashboard/GroupSummaryCard";
import { AvgCards, StatusHero } from "@/components/dashboard/StatusHero";

function mergeDevices(
  restDevices: DeviceSnapshot[],
  liveDevices: Record<number, DeviceSnapshot>
): DeviceSnapshot[] {
  const byId = new Map<number, DeviceSnapshot>();
  for (const d of restDevices) {
    byId.set(d.device_id, { ...d });
  }
  for (const [id, live] of Object.entries(liveDevices)) {
    const existing = byId.get(Number(id));
    byId.set(Number(id), {
      ...(existing ?? live),
      ...live,
      target_moisture: existing?.target_moisture ?? live.target_moisture,
      target_light: existing?.target_light ?? live.target_light,
      target_uv: existing?.target_uv ?? live.target_uv,
      profile_name: existing?.profile_name ?? live.profile_name,
      group_name: existing?.group_name ?? live.group_name,
      health: existing?.health ?? live.health,
      online: !live.stale,
    });
  }
  return Array.from(byId.values()).sort((a, b) => a.name.localeCompare(b.name));
}

export function DashboardTab({
  live,
  onNavigateToDevice,
}: {
  live: LiveState;
  onNavigateToDevice?: (deviceId: number) => void;
}) {
  const { t } = useLocale();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [history, setHistory] = useState<SensorPoint[]>([]);

  const load = useCallback(async () => {
    try {
      const [dash, hist] = await Promise.all([
        fetchDashboard(),
        fetchDashboardHistory(300),
      ]);
      setData(dash);
      setHistory(hist);
    } catch {

    }
  }, []);

  useEffect(() => {
    load();
  }, [load, live.devices, live.lastAlert]);

  useEffect(() => {
    const tmr = setInterval(load, 5000);
    return () => clearInterval(tmr);
  }, [load]);

  const mergedDevices = useMemo(() => {
    if (!data) return [];
    return mergeDevices(data.devices, live.devices);
  }, [data, live.devices]);

  const displayData = useMemo(() => {
    if (!data) return null;
    return { ...data, devices: mergedDevices };
  }, [data, mergedDevices]);

  if (!displayData) {
    return <p className="text-sm text-white/40">{t("dashboard.loading")}</p>;
  }

  const avgTargets = {
    moisture: displayData.avg_moisture,
    light: displayData.avg_light,
    uv: displayData.avg_uv,
  };

  const moistureSparkline = history
    .map((p) => p.moisture)
    .filter((v): v is number => v != null)
    .slice(-30);

  return (
    <div className="flex flex-col gap-6">
      <StatusHero
        data={displayData}
        liveConnected={live.connected}
        sparkline={moistureSparkline}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <AttentionPanel
          items={displayData.attention_items}
          onSelectDevice={onNavigateToDevice}
        />
        <AlertFeed
          initialAlerts={displayData.recent_alerts}
          onSelectDevice={onNavigateToDevice}
        />
      </div>

      <FleetChart data={history} avgTargets={avgTargets} />
      <AvgCards data={displayData} />
      <GroupSummaryGrid groups={displayData.group_summaries} />
      <DeviceMiniGrid devices={mergedDevices} onSelectDevice={onNavigateToDevice} />
    </div>
  );
}
