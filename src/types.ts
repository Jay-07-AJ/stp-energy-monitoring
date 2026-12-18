export type LinkState = "up" | "down" | "unknown" | "not_configured";

export type Reading = {
  id: number;
  device_id: string;
  sequence_number: number;
  timestamp: string;
  values: Record<string, number | null>;
  rssi: number | null;
  snr: number | null;
  communication_status: string;
  data_quality_status: string;
  stored_quality: string;
  origin: string;
  stale: boolean;
  age_seconds: number;
  field_sources: Record<string, string>;
  links: Record<string, string>;
};

export type AlertItem = {
  id: number;
  timestamp: string;
  parameter_key: string;
  parameter_name: string;
  unit: string;
  message: string;
  severity: string;
  actual_value: number | null;
  threshold_value: number | null;
  method: string;
  acknowledged: boolean;
  acknowledged_by: string | null;
  details: string | null;
};

export type Layer = { name: string; state: string; simulated: boolean; detail: string };

export type Overview = {
  mode: string;
  plant: { name: string; location: string; code: string; timezone: string };
  reading: Reading | null;
  kpis: { key: string; value: number | null }[];
  alerts: AlertItem[];
  system: {
    version: string;
    mode: string;
    database_ok: boolean;
    hosted_database_connected: boolean;
    public_url: string;
    last_reading_at: string | null;
    timezone: string;
    layers: Layer[];
    database: { driver?: string; host?: string | null; database?: string | null };
  };
};
