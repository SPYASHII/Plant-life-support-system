"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  Droplets,
  FolderPlus,
  Lightbulb,
  Pencil,
  PlugZap,
  Plus,
  Sun,
  Trash2,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import {
  Device,
  DeviceGroupTreeNode,
  DeviceSnapshot,
  PlantProfile,
  SensorPoint,
  assignDeviceGroup,
  assignGroupProfile,
  assignProfile,
  createGroup,
  deleteDevice,
  deleteGroup,
  disconnectDevice,
  fetchDeviceHistory,
  fetchDevices,
  fetchGroupTree,
  fetchProfiles,
  updateGroup,
} from "@/lib/api";
import { LiveState } from "@/hooks/usePlantWebSocket";
import { TelemetryChart } from "@/components/TelemetryChart";
import { useLocale } from "@/lib/locale";

type DeviceView = "all" | "groups" | "ungrouped";

type GroupNameDialog =
  | { kind: "rename"; groupId: number; initialName: string; isSubgroup: boolean }
  | { kind: "subgroup"; parentId: number };

export function DevicesTab({
  live,
  initialSelectedId = null,
  onClearInitialSelection,
}: {
  live: LiveState;
  initialSelectedId?: number | null;
  onClearInitialSelection?: () => void;
}) {
  const { t } = useLocale();
  const VIEW_TABS: { id: DeviceView; label: string }[] = [
    { id: "all", label: t("devices.view.all") },
    { id: "groups", label: t("devices.view.groups") },
    { id: "ungrouped", label: t("devices.view.ungrouped") },
  ];
  const [view, setView] = useState<DeviceView>("all");
  const [devices, setDevices] = useState<Device[]>([]);
  const [groupTree, setGroupTree] = useState<DeviceGroupTreeNode[]>([]);
  const [profiles, setProfiles] = useState<PlantProfile[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [newGroupName, setNewGroupName] = useState("");
  const [busy, setBusy] = useState(false);
  const [nameDialog, setNameDialog] = useState<GroupNameDialog | null>(null);

  const load = useCallback(async () => {
    try {
      const [devs, tree, profs] = await Promise.all([
        fetchDevices(),
        fetchGroupTree(),
        fetchProfiles(),
      ]);
      setDevices(devs);
      setGroupTree(tree);
      setProfiles(profs);
    } catch {

    }
  }, []);

  useEffect(() => {
    load();
  }, [load, live.devices]);

  useEffect(() => {
    if (initialSelectedId != null) {
      setSelected(initialSelectedId);
      onClearInitialSelection?.();
    }
  }, [initialSelectedId, onClearInitialSelection]);

  function collectGroupIds(nodes: DeviceGroupTreeNode[]): number[] {
    const ids: number[] = [];
    for (const n of nodes) {
      ids.push(n.id);
      ids.push(...collectGroupIds(n.children));
    }
    return ids;
  }

  function expandAll() {
    setExpanded(new Set(collectGroupIds(groupTree)));
  }

  function collapseAll() {
    setExpanded(new Set());
  }

  async function handleCreateGroup() {
    const name = newGroupName.trim();
    if (!name) return;
    setBusy(true);
    try {
      await createGroup(name);
      setNewGroupName("");
      await load();
    } catch (e) {
      alert(e instanceof Error ? e.message : t("devices.group.createFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function handleNameDialogSave(name: string) {
    if (!nameDialog) return;
    setBusy(true);
    try {
      if (nameDialog.kind === "rename") {
        await updateGroup(nameDialog.groupId, name);
      } else {
        await createGroup(name, nameDialog.parentId);
        setExpanded((s) => new Set(s).add(nameDialog.parentId));
      }
      setNameDialog(null);
      await load();
    } catch (e) {
      setBusy(false);
      throw e;
    }
    setBusy(false);
  }

  async function handleDeleteGroup(id: number) {
    if (!confirm(t("devices.group.deleteConfirm"))) return;
    setBusy(true);
    try {
      await deleteGroup(id);
      await load();
    } finally {
      setBusy(false);
    }
  }

  async function handleGroupProfile(groupId: number, profileId: number | null) {
    setBusy(true);
    try {
      await assignGroupProfile(groupId, profileId);
      await load();
    } finally {
      setBusy(false);
    }
  }

  async function handleDisconnect(id: number) {
    try {
      await disconnectDevice(id);
      await load();
    } catch (e) {
      alert(e instanceof Error ? e.message : t("common.error.disconnect"));
    }
  }

  async function handleDelete(id: number) {
    try {
      await deleteDevice(id);
      await load();
    } catch (e) {
      alert(e instanceof Error ? e.message : t("common.error.delete"));
    }
  }

  if (selected !== null) {
    return (
      <DeviceDetail
        deviceId={selected}
        live={live.devices[selected]}
        groupTree={groupTree}
        onBack={() => setSelected(null)}
        onUpdated={load}
      />
    );
  }

  const ungrouped = devices.filter((d) => !d.group_id);
  const displayDevices =
    view === "all" ? devices : view === "ungrouped" ? ungrouped : [];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2">
        {VIEW_TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setView(tab.id)}
            className={`rounded-xl px-4 py-2 text-sm font-medium transition-colors ${
              view === tab.id
                ? "bg-emerald-600 text-white"
                : "bg-white/5 text-white/50 hover:bg-white/10 hover:text-white"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
        {view === "groups" ? (
          <>
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <input
                value={newGroupName}
                onChange={(e) => setNewGroupName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    void handleCreateGroup();
                  }
                }}
                placeholder={t("devices.group.placeholder")}
                className="form-select min-w-[160px] flex-1 rounded-lg px-3 py-2 text-sm ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
              />
              <button
                type="button"
                onClick={() => handleCreateGroup()}
                disabled={busy || !newGroupName.trim()}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-2 text-sm text-white hover:bg-emerald-500 disabled:opacity-40"
              >
                <Plus className="h-4 w-4" /> {t("devices.group.add")}
              </button>
              <button
                onClick={expandAll}
                className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white/60 hover:bg-white/10"
              >
                {t("devices.group.expandAll")}
              </button>
              <button
                onClick={collapseAll}
                className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white/60 hover:bg-white/10"
              >
                {t("devices.group.collapseAll")}
              </button>
            </div>
            {groupTree.length === 0 ? (
              <p className="text-sm text-white/30">{t("devices.group.empty")}</p>
            ) : (
              <ul className="flex flex-col gap-1">
                {groupTree.map((node) => (
                  <GroupNode
                    key={node.id}
                    node={node}
                    depth={0}
                    expanded={expanded}
                    onToggle={(id) =>
                      setExpanded((s) => {
                        const next = new Set(s);
                        if (next.has(id)) next.delete(id);
                        else next.add(id);
                        return next;
                      })
                    }
                    profiles={profiles}
                    live={live}
                    busy={busy}
                    onSelectDevice={setSelected}
                    onDisconnect={handleDisconnect}
                    onDelete={handleDelete}
                    onAssignProfile={handleGroupProfile}
                    onCreateSubgroup={(parentId) =>
                      setNameDialog({ kind: "subgroup", parentId })
                    }
                    onDeleteGroup={handleDeleteGroup}
                    onRenameGroup={(id, currentName, isSubgroup) =>
                      setNameDialog({
                        kind: "rename",
                        groupId: id,
                        initialName: currentName,
                        isSubgroup,
                      })
                    }
                  />
                ))}
              </ul>
            )}
          </>
        ) : (
          <>
            <h2 className="mb-4 text-sm font-medium text-white/50">
              {view === "all" ? t("devices.allTitle") : t("devices.ungroupedTitle")}
            </h2>
            {displayDevices.length === 0 ? (
              <p className="text-sm text-white/30">{t("devices.empty")}</p>
            ) : (
              <ul className="flex flex-col divide-y divide-white/5">
                {displayDevices.map((d) => (
                  <DeviceRow
                    key={d.id}
                    device={d}
                    live={live.devices[d.id]}
                    onSelect={() => setSelected(d.id)}
                    onDisconnect={() => handleDisconnect(d.id)}
                    onDelete={() => handleDelete(d.id)}
                  />
                ))}
              </ul>
            )}
          </>
        )}
      </div>

      {nameDialog && (
        <GroupNameModal
          dialog={nameDialog}
          busy={busy}
          onClose={() => setNameDialog(null)}
          onSave={handleNameDialogSave}
        />
      )}
    </div>
  );
}

function GroupNode({
  node,
  depth,
  expanded,
  onToggle,
  profiles,
  live,
  busy,
  onSelectDevice,
  onDisconnect,
  onDelete,
  onAssignProfile,
  onCreateSubgroup,
  onDeleteGroup,
  onRenameGroup,
}: {
  node: DeviceGroupTreeNode;
  depth: number;
  expanded: Set<number>;
  onToggle: (id: number) => void;
  profiles: PlantProfile[];
  live: LiveState;
  busy: boolean;
  onSelectDevice: (id: number) => void;
  onDisconnect: (id: number) => void;
  onDelete: (id: number) => void;
  onAssignProfile: (groupId: number, profileId: number | null) => void;
  onCreateSubgroup: (parentId: number) => void;
  onDeleteGroup: (id: number) => void;
  onRenameGroup: (id: number, currentName: string, isSubgroup: boolean) => void;
}) {
  const { t } = useLocale();
  const isOpen = expanded.has(node.id);
  const isTopLevel = depth === 0;
  const pad = depth * 16 + 4;

  return (
    <li className="rounded-lg ring-1 ring-white/5">
      <div
        className="flex flex-wrap items-center gap-2 py-2 pr-2"
        style={{ paddingLeft: pad }}
      >
        <button
          onClick={() => onToggle(node.id)}
          className="flex items-center gap-2 text-left hover:text-emerald-300"
        >
          {isOpen ? (
            <ChevronDown className="h-4 w-4 shrink-0 text-white/40" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0 text-white/40" />
          )}
          <span className="text-sm font-semibold text-white">{node.name}</span>
        </button>
        <select
          value={node.assigned_profile_id ?? ""}
          disabled={busy}
          onChange={(e) =>
            onAssignProfile(node.id, e.target.value ? Number(e.target.value) : null)
          }
          className="form-select max-w-[180px] rounded-lg px-2 py-1 text-xs ring-1 ring-white/10 outline-none"
          title={t("devices.templateGroup")}
        >
          <option value="">— {t("devices.template")} —</option>
          {profiles.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        {isTopLevel && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onCreateSubgroup(node.id);
            }}
            disabled={busy}
            title={t("devices.createSubgroup")}
            className="rounded p-1 text-white/40 hover:bg-white/10 hover:text-emerald-400 disabled:opacity-30"
          >
            <FolderPlus className="h-4 w-4" />
          </button>
        )}
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onRenameGroup(node.id, node.name, !isTopLevel);
          }}
          disabled={busy}
          title={t("devices.group.rename")}
          className="rounded p-1 text-white/40 hover:bg-white/10 hover:text-emerald-400 disabled:opacity-30"
        >
          <Pencil className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onDeleteGroup(node.id);
          }}
          disabled={busy}
          className="rounded p-1 text-white/40 hover:bg-red-500/10 hover:text-red-400"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
      {isOpen && (
        <div className="pb-2">
          {node.devices.map((d) => (
            <div key={d.id} style={{ paddingLeft: pad + 20 }}>
              <DeviceRow
                device={d}
                live={live.devices[d.id]}
                onSelect={() => onSelectDevice(d.id)}
                onDisconnect={() => onDisconnect(d.id)}
                onDelete={() => onDelete(d.id)}
                compact
              />
            </div>
          ))}
          {node.children.map((child) => (
            <GroupNode
              key={child.id}
              node={child}
              depth={depth + 1}
              expanded={expanded}
              onToggle={onToggle}
              profiles={profiles}
              live={live}
              busy={busy}
              onSelectDevice={onSelectDevice}
              onDisconnect={onDisconnect}
              onDelete={onDelete}
              onAssignProfile={onAssignProfile}
              onCreateSubgroup={onCreateSubgroup}
              onDeleteGroup={onDeleteGroup}
              onRenameGroup={onRenameGroup}
            />
          ))}
          {node.devices.length === 0 && node.children.length === 0 && (
            <p
              className="py-2 text-xs text-white/25"
              style={{ paddingLeft: pad + 20 }}
            >
              {t("common.empty")}
            </p>
          )}
        </div>
      )}
    </li>
  );
}

function GroupNameModal({
  dialog,
  busy,
  onClose,
  onSave,
}: {
  dialog: GroupNameDialog;
  busy: boolean;
  onClose: () => void;
  onSave: (name: string) => Promise<void>;
}) {
  const { t } = useLocale();
  const initial =
    dialog.kind === "rename" ? dialog.initialName : "";
  const [name, setName] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const title =
    dialog.kind === "subgroup"
      ? t("devices.group.createSubgroupTitle")
      : dialog.isSubgroup
        ? t("devices.group.renameSubgroupTitle")
        : t("devices.group.renameTitle");

  const placeholder =
    dialog.kind === "subgroup"
      ? t("devices.group.subgroupPlaceholder")
      : t("devices.group.placeholder");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return;
    if (dialog.kind === "rename" && trimmed === dialog.initialName) {
      onClose();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave(trimmed);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : dialog.kind === "rename"
            ? t("devices.group.renameFailed")
            : t("devices.group.createFailed")
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl bg-[var(--card)] p-6 ring-1 ring-[var(--card-border)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold text-white">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-white/40 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-xs font-medium text-white/50">
              {t("devices.group.nameField")}
            </span>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={placeholder}
              autoFocus
              className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
            />
          </label>
          {error && <p className="text-xs text-red-400">{error}</p>}

          <div className="mt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl px-4 py-2 text-sm text-white/60 hover:bg-white/5"
            >
              {t("common.cancel")}
            </button>
            <button
              type="submit"
              disabled={saving || busy || !name.trim()}
              className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
            >
              {t("common.save")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function DeviceRow({
  device: d,
  live: snap,
  onSelect,
  onDisconnect,
  onDelete,
  compact,
}: {
  device: Device;
  live: DeviceSnapshot | undefined;
  onSelect: () => void;
  onDisconnect: () => void;
  onDelete: () => void;
  compact?: boolean;
}) {
  const { t } = useLocale();
  const online = snap ? !snap.stale : d.status === "online";
  return (
    <div className={`flex items-center gap-2 ${compact ? "py-1" : ""}`}>
      <button
        onClick={onSelect}
        className={`flex flex-1 items-center justify-between gap-3 text-left transition-colors hover:bg-white/5 ${
          compact ? "rounded-lg px-2 py-2" : "py-3"
        }`}
      >
        <div className="flex items-center gap-3">
          <span
            className={`flex h-8 w-8 items-center justify-center rounded-lg ${
              online ? "bg-emerald-500/10 text-emerald-400" : "bg-red-500/10 text-red-400"
            }`}
          >
            {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          </span>
          <div>
            <p className="text-sm font-medium text-white">{d.name}</p>
            {!compact && (
              <p className="text-xs text-white/30">{d.ip_address || "—"}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs">
          {snap?.latest?.moisture != null && (
            <span className="text-emerald-300/70">{snap.latest.moisture}%</span>
          )}
          {snap?.pump_on && <Droplets className="h-3.5 w-3.5 text-sky-400" />}
          {snap?.lamp_on && <Lightbulb className="h-3.5 w-3.5 text-amber-400" />}
          {snap?.uv_lamp_on && <Sun className="h-3.5 w-3.5 text-violet-400" />}
          <span className={online ? "text-emerald-400" : "text-red-400"}>
            {online ? t("dashboard.online") : t("dashboard.offline")}
          </span>
        </div>
      </button>
      {online && (
        <button
          onClick={onDisconnect}
          title={t("devices.disconnect")}
          className="rounded-lg p-2 text-white/40 hover:bg-amber-500/10 hover:text-amber-400"
        >
          <PlugZap className="h-4 w-4" />
        </button>
      )}
      {!online && (
        <button
          onClick={onDelete}
          title={t("devices.delete")}
          className="rounded-lg p-2 text-white/40 hover:bg-red-500/10 hover:text-red-400"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

function flattenGroups(nodes: DeviceGroupTreeNode[]): DeviceGroupTreeNode[] {
  const out: DeviceGroupTreeNode[] = [];
  for (const n of nodes) {
    out.push(n);
    out.push(...flattenGroups(n.children));
  }
  return out;
}

function DeviceDetail({
  deviceId,
  live,
  groupTree,
  onBack,
  onUpdated,
}: {
  deviceId: number;
  live: DeviceSnapshot | undefined;
  groupTree: DeviceGroupTreeNode[];
  onBack: () => void;
  onUpdated: () => void;
}) {
  const { t } = useLocale();
  const [device, setDevice] = useState<Device | null>(null);
  const [profiles, setProfiles] = useState<PlantProfile[]>([]);
  const [history, setHistory] = useState<SensorPoint[]>([]);
  const [busy, setBusy] = useState(false);

  const allGroups = flattenGroups(groupTree);

  const loadHistory = useCallback(async () => {
    try {
      setHistory(await fetchDeviceHistory(deviceId, 200));
    } catch {

    }
  }, [deviceId]);

  useEffect(() => {
    (async () => {
      try {
        const [devs, profs] = await Promise.all([fetchDevices(), fetchProfiles()]);
        setDevice(devs.find((d) => d.id === deviceId) ?? null);
        setProfiles(profs);
      } catch {

      }
    })();
    loadHistory();
    const timer = setInterval(loadHistory, 5000);
    return () => clearInterval(timer);
  }, [deviceId, loadHistory]);

  async function handleAssign(profileId: number | null) {
    setBusy(true);
    try {
      const updated = await assignProfile(deviceId, profileId);
      setDevice(updated);
    } finally {
      setBusy(false);
    }
  }

  async function handleAssignGroup(groupId: number | null) {
    setBusy(true);
    try {
      const updated = await assignDeviceGroup(deviceId, groupId);
      setDevice(updated);
      await onUpdated();
    } finally {
      setBusy(false);
    }
  }

  async function handleDisconnect() {
    setBusy(true);
    try {
      await disconnectDevice(deviceId);
      onBack();
    } catch (e) {
      alert(e instanceof Error ? e.message : t("common.error.disconnect"));
    } finally {
      setBusy(false);
    }
  }

  const online = live ? !live.stale : device?.status === "online";

  return (
    <div className="flex flex-col gap-6">
      <button
        onClick={onBack}
        className="inline-flex w-fit items-center gap-2 text-sm text-white/50 hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" /> {t("common.back")}
      </button>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
          <h2 className="mb-1 text-lg font-semibold text-white">
            {device?.name ?? `Device ${deviceId}`}
          </h2>
          <p className="mb-4 text-xs text-white/30">
            {device?.ip_address || "—"} ·{" "}
            <span className={online ? "text-emerald-400" : "text-red-400"}>
              {online ? t("dashboard.online") : t("dashboard.offline")}
            </span>
          </p>

          <div className="mb-4 grid grid-cols-3 gap-2 text-center">
            <LiveStat label={t("device.moisture")} value={live?.latest?.moisture} unit="%" />
            <LiveStat label={t("device.light")} value={live?.latest?.light} unit="" />
            <LiveStat label={t("device.uv")} value={live?.latest?.uv} unit="" />
          </div>

          <div className="mb-4 flex flex-col gap-2">
            <Actuator
              label={t("device.pump")}
              on={!!live?.pump_on}
              valueText={live?.pump_on ? t("common.on") : t("common.off")}
              icon={<Droplets className="h-4 w-4" />}
            />
            <Actuator
              label={t("device.regularLamp")}
              on={!!live?.lamp_on}
              valueText={
                live?.lamp_on
                  ? `${Math.round(live?.lamp_brightness ?? 0)} lux`
                  : t("common.off")
              }
              icon={<Lightbulb className="h-4 w-4" />}
              activeClass="bg-amber-500/10 text-amber-300 ring-amber-500/30"
            />
            <Actuator
              label={t("device.uvLamp")}
              on={!!live?.uv_lamp_on}
              valueText={
                live?.uv_lamp_on
                  ? `${Math.round(live?.uv_lamp_percent ?? 0)}%`
                  : t("common.off")
              }
              icon={<Sun className="h-4 w-4" />}
              activeClass="bg-violet-500/10 text-violet-300 ring-violet-500/30"
            />
          </div>

          <label className="mb-1 block text-xs font-medium text-white/50">{t("devices.groupLabel")}</label>
          <select
            value={device?.group_id ?? ""}
            disabled={busy}
            onChange={(e) =>
              handleAssignGroup(e.target.value ? Number(e.target.value) : null)
            }
            className="form-select mb-3 w-full rounded-lg px-3 py-2 text-sm ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
          >
            <option value="">— {t("devices.noGroup")} —</option>
            {allGroups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.parent_id ? `↳ ${g.name}` : g.name}
              </option>
            ))}
          </select>

          <label className="mb-1 block text-xs font-medium text-white/50">
            {t("devices.plantTemplate")}
          </label>
          <select
            value={device?.assigned_profile_id ?? ""}
            disabled={busy}
            onChange={(e) =>
              handleAssign(e.target.value ? Number(e.target.value) : null)
            }
            className="form-select w-full rounded-lg px-3 py-2 text-sm ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
          >
            <option value="">— {t("device.none")} —</option>
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <div className="mt-4 flex flex-wrap gap-2">
            {online && (
              <button
                type="button"
                onClick={handleDisconnect}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-xl bg-amber-600/80 px-4 py-2 text-sm font-medium text-white hover:bg-amber-500 disabled:opacity-40"
              >
                <PlugZap className="h-4 w-4" /> {t("devices.disconnect")}
              </button>
            )}
          </div>
        </div>

        <div className="lg:col-span-2">
          <TelemetryChart data={history} />
        </div>
      </div>
    </div>
  );
}

function LiveStat({
  label,
  value,
  unit,
}: {
  label: string;
  value: number | null | undefined;
  unit: string;
}) {
  return (
    <div className="rounded-lg bg-white/5 px-2 py-3">
      <p className="text-xs text-white/40">{label}</p>
      <p className="text-lg font-bold tabular-nums text-white">
        {value != null ? `${value}${unit}` : "—"}
      </p>
    </div>
  );
}

function Actuator({
  label,
  on,
  valueText,
  icon,
  activeClass = "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30",
}: {
  label: string;
  on: boolean;
  valueText: string;
  icon: React.ReactNode;
  activeClass?: string;
}) {
  return (
    <div
      className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ring-1 ${
        on ? activeClass : "bg-white/5 text-white/40 ring-white/10"
      }`}
    >
      {icon}
      {label}: {valueText}
    </div>
  );
}
