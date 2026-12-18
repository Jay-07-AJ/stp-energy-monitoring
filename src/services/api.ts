import axios from "axios";

export const api = axios.create();

let apiBase = "";

export async function loadRuntimeConfig() {
  try {
    const response = await fetch("/config.json", { cache: "no-store" });
    if (response.ok) {
      const data = await response.json();
      apiBase = String(data.apiUrl || "").replace(/\/$/, "");
    }
  } catch {
    apiBase = "";
  }
  api.defaults.baseURL = apiBase || undefined;
}

export function telemetrySocketUrl() {
  if (apiBase) {
    const url = new URL(apiBase);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    url.pathname = "/ws/telemetry";
    url.search = "";
    return url.toString();
  }
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${window.location.host}/ws/telemetry`;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("stp_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(error),
);

export function errorText(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (error.message) return error.message;
  }
  return "The request could not be completed.";
}
