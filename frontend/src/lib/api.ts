
export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL;
  }
  if (typeof window !== "undefined") {
    return window.location.origin;
  }
  return "http://127.0.0.1:8000";
}

export function getWsClientUrl(): string {
  if (process.env.NEXT_PUBLIC_WS_URL) {
    return process.env.NEXT_PUBLIC_WS_URL;
  }
  if (typeof window !== "undefined") {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}/ws/client`;
  }
  return "ws://127.0.0.1:8000/ws/client";
}

const TOKEN_KEY = "sap_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_KEY, token);
  else window.localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${getApiBase()}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (res.status === 401) {
    setToken(null);
    throw new ApiError(401, "Unauthorized");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {

    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export interface SensorPoint {
  timestamp: string;
  moisture: number | null;
  light: number | null;
  uv: number | null;
}

export interface PlantProfile {
  id: number;
  name: string;
  target_moisture: number;
  target_light: number;
  target_uv: number;
}

export type ProfileInput = Omit<PlantProfile, "id">;

export interface Device {
  id: number;
  name: string;
  ip_address: string;
  status: string;
  last_seen: string;
  assigned_profile_id: number | null;
  group_id: number | null;
}

export interface DeviceGroup {
  id: number;
  name: string;
  parent_id: number | null;
  assigned_profile_id: number | null;
}

export interface DeviceGroupTreeNode extends DeviceGroup {
  children: DeviceGroupTreeNode[];
  devices: Device[];
}

export interface Alert {
  id: number;
  timestamp: string;
  device_id: number | null;
  device_name?: string | null;
  level: string;
  message: string;
  message_key?: string | null;
  message_params?: Record<string, unknown> | null;
}

export interface AttentionItem {
  device_id: number;
  name: string;
  level: string;
  reason: string;
  metric?: string | null;
  value?: number | null;
  target?: number | null;
}

export interface ActuatorSummary {
  pumps_on: number;
  lamps_on: number;
  uv_lamps_on: number;
}

export interface GroupSummary {
  group_id: number;
  name: string;
  total_devices: number;
  online_devices: number;
  avg_moisture: number | null;
  avg_light: number | null;
  avg_uv: number | null;
  profile_name: string | null;
  worst_device: { device_id: number; name: string; health: number } | null;
}

export interface DeviceSnapshot {
  device_id: number;
  name: string;
  ip_address: string;
  pump_on: boolean;
  lamp_on: boolean;
  lamp_brightness: number;
  uv_lamp_on: boolean;
  uv_lamp_percent: number;
  stale: boolean;
  latest: {
    moisture: number | null;
    light: number | null;
    uv: number | null;
    timestamp: string;
  } | null;
  target_moisture?: number;
  target_light?: number;
  target_uv?: number;
  profile_name?: string | null;
  group_name?: string | null;
  health?: number | null;
  online?: boolean;
}

export interface DashboardSummary {
  total_devices: number;
  online_devices: number;
  offline_devices: number;
  avg_moisture: number | null;
  avg_light: number | null;
  avg_uv: number | null;
  health_score: number;
  status_level: "healthy" | "attention" | "critical";
  actuator_summary: ActuatorSummary;
  attention_items: AttentionItem[];
  group_summaries: GroupSummary[];
  devices: DeviceSnapshot[];
  recent_alerts: Alert[];
}

export interface Settings {
  server_port: number;
  ui_language: "en" | "uk";
  telegram_enabled: boolean;
  telegram_linked: boolean;
  telegram_pairing_code: string | null;
  telegram_bot_configured: boolean;
  telegram_language: "en" | "uk";
  critical_log_cooldown_sec: number;
  critical_telegram_cooldown_sec: number;
}

export async function login(username: string, password: string) {
  const data = await request<{ access_token: string; username: string }>(
    "/api/auth/login",
    { method: "POST", body: JSON.stringify({ username, password }) }
  );
  setToken(data.access_token);
  return data;
}

export function logout() {
  setToken(null);
}

export const fetchMe = () => request<{ username: string }>("/api/auth/me");

export const changePassword = (current_password: string, new_password: string) =>
  request<{ success: boolean }>("/api/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password, new_password }),
  });

export const fetchDashboard = () => request<DashboardSummary>("/api/dashboard");
export const fetchDashboardHistory = (limit = 300) =>
  request<SensorPoint[]>(`/api/dashboard/history?limit=${limit}`);
export const fetchAlerts = (limit = 50) => request<Alert[]>(`/api/alerts?limit=${limit}`);

export const fetchProfiles = () => request<PlantProfile[]>("/api/profiles");
export const createProfile = (body: ProfileInput) =>
  request<PlantProfile>("/api/profiles", { method: "POST", body: JSON.stringify(body) });
export const updateProfile = (id: number, body: ProfileInput) =>
  request<PlantProfile>(`/api/profiles/${id}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteProfile = (id: number) =>
  request<{ success: boolean }>(`/api/profiles/${id}`, { method: "DELETE" });

export const fetchDevices = () => request<Device[]>("/api/devices");
export const fetchDevice = (id: number) => request<Device>(`/api/devices/${id}`);
export const deleteDevice = (id: number) =>
  request<{ success: boolean }>(`/api/devices/${id}`, { method: "DELETE" });
export const disconnectDevice = (id: number) =>
  request<{ success: boolean; device_id: number }>(`/api/devices/${id}/disconnect`, {
    method: "POST",
  });
export const assignProfile = (deviceId: number, profileId: number | null) =>
  request<Device>(`/api/devices/${deviceId}/assign-profile`, {
    method: "POST",
    body: JSON.stringify({ profile_id: profileId }),
  });
export const assignDeviceGroup = (deviceId: number, groupId: number | null) =>
  request<Device>(`/api/devices/${deviceId}/assign-group`, {
    method: "POST",
    body: JSON.stringify({ group_id: groupId }),
  });
export const fetchDeviceHistory = (deviceId: number, limit = 200) =>
  request<SensorPoint[]>(`/api/devices/${deviceId}/history?limit=${limit}`);

export const fetchGroupTree = () =>
  request<DeviceGroupTreeNode[]>("/api/groups/tree");
export const createGroup = (name: string, parentId?: number | null) =>
  request<DeviceGroup>("/api/groups", {
    method: "POST",
    body: JSON.stringify({ name, parent_id: parentId ?? null }),
  });
export const updateGroup = (id: number, name: string) =>
  request<DeviceGroup>(`/api/groups/${id}`, {
    method: "PUT",
    body: JSON.stringify({ name }),
  });
export const deleteGroup = (id: number) =>
  request<{ success: boolean }>(`/api/groups/${id}`, { method: "DELETE" });
export const assignGroupProfile = (groupId: number, profileId: number | null) =>
  request<DeviceGroup>(`/api/groups/${groupId}/assign-profile`, {
    method: "POST",
    body: JSON.stringify({ profile_id: profileId }),
  });

export const fetchSettings = () => request<Settings>("/api/settings");
export const updateSettings = (body: Partial<Settings>) =>
  request<Settings>("/api/settings", {
    method: "PUT",
    body: JSON.stringify(body),
  });

export const unlinkTelegram = () =>
  request<Settings>("/api/settings/telegram/unlink", { method: "POST" });
