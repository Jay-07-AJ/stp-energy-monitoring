import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, errorText, telemetrySocketUrl } from "../services/api";
import type { Overview, Reading } from "../types";
function modeOf(reading: Reading | null) {
  if (!reading) return "unavailable";
  if (reading.origin === "simulator" || reading.stored_quality === "simulated") return "simulated";
  if (reading.origin === "meter" && !reading.stale && reading.age_seconds <= 20 && reading.links?.meter !== "down" && reading.links?.lora !== "down") return "live";
  if (reading.stale || reading.age_seconds > 20 || reading.data_quality_status === "offline" || reading.links?.meter === "down" || reading.links?.lora === "down") return "offline";
  return reading.data_quality_status || "unavailable";
}

type PlantValue = {
  overview: Overview | null;
  loading: boolean;
  error: string;
  connected: boolean;
  refresh: () => Promise<void>;
};

const PlantContext = createContext<PlantValue | null>(null);

export function PlantProvider({ children }: { children: React.ReactNode }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);

  const refresh = useCallback(async () => {
    const response = await api.get<Overview>("/api/dashboard/overview");
    setOverview(response.data);
    setError("");
  }, []);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let stopped = false;
    let retry = 0;
    setLoading(true);
    refresh().catch((reason) => setError(errorText(reason))).finally(() => setLoading(false));
    const connect = () => {
      if (stopped) return;
      socket = new WebSocket(telemetrySocketUrl());
      socket.onopen = () => setConnected(true);
      socket.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        if (payload.type !== "telemetry") return;
        const reading = payload.reading as Reading;
        setOverview((current) => current ? { ...current, reading, mode: modeOf(reading) } : current);
      };
      socket.onclose = () => {
        setConnected(false);
        retry = window.setTimeout(connect, 3000);
      };
    };
    connect();
    const poll = window.setInterval(() => { refresh().catch(() => undefined); }, 10000);
    return () => {
      stopped = true;
      window.clearTimeout(retry);
      window.clearInterval(poll);
      socket?.close();
    };
  }, [refresh]);

  return <PlantContext.Provider value={{ overview, loading, error, connected, refresh }}>{children}</PlantContext.Provider>;
}

export function usePlant() {
  const value = useContext(PlantContext);
  if (!value) throw new Error("PlantProvider missing");
  return value;
}
