"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { DeviceSnapshot, getWsClientUrl } from "@/lib/api";

interface WsMessage {
  type: "telemetry" | "devices" | "event" | "alert";
  device_id?: number;
  name?: string;
  moisture?: number | null;
  light?: number | null;
  uv?: number | null;
  timestamp?: string;
  pump_on?: boolean;
  lamp_on?: boolean;
  lamp_brightness?: number;
  uv_lamp_on?: boolean;
  uv_lamp_percent?: number;
  failure?: boolean;
  devices?: DeviceSnapshot[];
  message?: string;
  level?: string;
}

export interface LiveState {
  connected: boolean;
  devices: Record<number, DeviceSnapshot>;
  lastEvent: string | null;
  lastAlert: string | null;
}

export function usePlantWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [state, setState] = useState<LiveState>({
    connected: false,
    devices: {},
    lastEvent: null,
    lastAlert: null,
  });

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(getWsClientUrl());
    wsRef.current = ws;

    ws.onopen = () => setState((s) => ({ ...s, connected: true }));
    ws.onclose = () => {
      setState((s) => ({ ...s, connected: false }));
      reconnectTimer.current = setTimeout(connect, 3000);
    };
    ws.onerror = () => ws.close();

    ws.onmessage = (event) => {
      let msg: WsMessage;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      if (msg.type === "devices" && msg.devices) {
        const map: Record<number, DeviceSnapshot> = {};
        for (const d of msg.devices) map[d.device_id] = d;
        setState((s) => ({ ...s, devices: map }));
      } else if (msg.type === "telemetry" && msg.device_id != null) {
        const sensorFailure = msg.failure === true;
        setState((s) => ({
          ...s,
          devices: {
            ...s.devices,
            [msg.device_id!]: {
              device_id: msg.device_id!,
              name: msg.name ?? s.devices[msg.device_id!]?.name ?? "Device",
              ip_address: s.devices[msg.device_id!]?.ip_address ?? "",
              pump_on: msg.pump_on ?? false,
              lamp_on: msg.lamp_on ?? false,
              lamp_brightness: msg.lamp_brightness ?? 0,
              uv_lamp_on: msg.uv_lamp_on ?? false,
              uv_lamp_percent: msg.uv_lamp_percent ?? 0,
              stale: false,
              latest: sensorFailure
                ? {
                    moisture: null,
                    light: null,
                    uv: null,
                    timestamp: msg.timestamp ?? new Date().toISOString(),
                  }
                : {
                    moisture: msg.moisture ?? null,
                    light: msg.light ?? null,
                    uv: msg.uv ?? null,
                    timestamp: msg.timestamp ?? new Date().toISOString(),
                  },
            },
          },
        }));
      } else if (msg.type === "event") {
        setState((s) => ({ ...s, lastEvent: msg.message ?? null }));
      } else if (msg.type === "alert") {
        setState((s) => ({ ...s, lastAlert: msg.message ?? null }));
      }
    };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  return state;
}
