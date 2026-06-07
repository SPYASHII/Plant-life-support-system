"use client";

import { useEffect, useState } from "react";
import { Pencil, Plus, Trash2, X } from "lucide-react";
import {
  PlantProfile,
  ProfileInput,
  createProfile,
  deleteProfile,
  fetchProfiles,
  updateProfile,
} from "@/lib/api";
import { useLocale } from "@/lib/locale";

const EMPTY: ProfileInput = {
  name: "",
  target_moisture: 50,
  target_light: 600,
  target_uv: 3,
};

const UV_LAMP_MAX_TARGET = 14;

export function ProfilesTab() {
  const { t } = useLocale();
  const [profiles, setProfiles] = useState<PlantProfile[]>([]);
  const [editing, setEditing] = useState<PlantProfile | "new" | null>(null);

  async function load() {
    try {
      setProfiles(await fetchProfiles());
    } catch {

    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleDelete(id: number) {
    await deleteProfile(id);
    await load();
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-white/50">{t("profiles.title")}</h2>
        <button
          onClick={() => setEditing("new")}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
        >
          <Plus className="h-4 w-4" /> {t("profiles.new")}
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {profiles.map((p) => (
          <div
            key={p.id}
            className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]"
          >
            <div className="mb-3 flex items-start justify-between">
              <h3 className="font-medium text-white">{p.name}</h3>
              <div className="flex gap-1">
                <button
                  onClick={() => setEditing(p)}
                  className="rounded-lg p-1.5 text-white/40 hover:bg-white/5 hover:text-white"
                >
                  <Pencil className="h-4 w-4" />
                </button>
                <button
                  onClick={() => handleDelete(p.id)}
                  className="rounded-lg p-1.5 text-white/40 hover:bg-red-500/10 hover:text-red-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
            <dl className="flex flex-col gap-1 text-sm">
              <Row label={t("profiles.targetMoisture")} value={`${p.target_moisture}%`} />
              <Row label={t("profiles.targetLight")} value={`${p.target_light} lux`} />
              <Row label={t("profiles.targetUv")} value={`${p.target_uv}`} />
            </dl>
          </div>
        ))}
      </div>

      {editing && (
        <ProfileModal
          initial={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={async () => {
            setEditing(null);
            await load();
          }}
        />
      )}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <dt className="text-white/40">{label}</dt>
      <dd className="tabular-nums text-white/80">{value}</dd>
    </div>
  );
}

function ProfileModal({
  initial,
  onClose,
  onSaved,
}: {
  initial: PlantProfile | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useLocale();
  const [form, setForm] = useState<ProfileInput>(
    initial
      ? {
          name: initial.name,
          target_moisture: initial.target_moisture,
          target_light: initial.target_light,
          target_uv: initial.target_uv,
        }
      : EMPTY
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save() {
    if (form.target_uv > UV_LAMP_MAX_TARGET) {
      setError(t("profiles.targetUvInvalid"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (initial) await updateProfile(initial.id, form);
      else await createProfile(form);
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("profiles.saveFailed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <div className="w-full max-w-md rounded-2xl bg-[var(--card)] p-6 ring-1 ring-[var(--card-border)]">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold text-white">
            {initial ? t("profiles.edit") : t("profiles.new")}
          </h3>
          <button onClick={onClose} className="text-white/40 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex flex-col gap-3">
          <NumField
            label={t("profiles.name")}
            type="text"
            value={form.name}
            onChange={(v) => setForm({ ...form, name: String(v) })}
          />
          <NumField
            label={t("profiles.targetMoistureField")}
            value={form.target_moisture}
            onChange={(v) => setForm({ ...form, target_moisture: Number(v) })}
          />
          <NumField
            label={t("profiles.targetLightField")}
            value={form.target_light}
            onChange={(v) => setForm({ ...form, target_light: Number(v) })}
          />
          <NumField
            label={t("profiles.targetUvField")}
            value={form.target_uv}
            min={0}
            max={UV_LAMP_MAX_TARGET}
            onChange={(v) => setForm({ ...form, target_uv: Number(v) })}
          />
          {error && <p className="text-xs text-red-400">{error}</p>}
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-sm text-white/60 hover:bg-white/5"
          >
            {t("common.cancel")}
          </button>
          <button
            onClick={save}
            disabled={busy || !form.name}
            className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
          >
            {t("common.save")}
          </button>
        </div>
      </div>
    </div>
  );
}

function NumField({
  label,
  value,
  onChange,
  type = "number",
  min,
  max,
}: {
  label: string;
  value: string | number;
  onChange: (v: string | number) => void;
  type?: "number" | "text";
  min?: number;
  max?: number;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs font-medium text-white/50">{label}</span>
      <input
        type={type}
        value={value}
        min={min}
        max={max}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-lg bg-white/5 px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-emerald-500/40"
      />
    </label>
  );
}
