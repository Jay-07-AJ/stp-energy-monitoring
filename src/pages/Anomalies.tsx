import { useEffect, useState } from "react";
import { api, errorText } from "../services/api";
import { Badge } from "../components/common/Status";
import { formatTime, formatValue } from "../config/parameters";
import type { AlertItem } from "../types";

type Threshold = { parameter_key: string; name: string; unit: string; enabled: boolean; warning_min: number | null; warning_max: number | null; critical_min: number | null; critical_max: number | null };

export function AnomaliesPage() {
  const [items, setItems] = useState<AlertItem[]>([]);
  const [thresholds, setThresholds] = useState<Threshold[]>([]);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  function load() {
    api.get("/api/anomalies").then((response) => setItems(response.data.items || []));
    api.get("/api/anomalies/thresholds").then((response) => setThresholds(response.data.items || []));
  }
  useEffect(load, []);

  async function detect() {
    setError("");
    try {
      const response = await api.post("/api/anomalies/detect");
      setNote(`Detection finished. New alerts recorded: ${response.data.created}. ${(response.data.notes || []).join(" ")}`);
      load();
    } catch (reason) { setError(errorText(reason)); }
  }

  async function ack(id: number) {
    await api.put(`/api/anomalies/${id}/acknowledge`);
    load();
  }

  async function save() {
    await api.put("/api/anomalies/thresholds", { items: thresholds });
    setNote("Thresholds saved.");
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Anomaly detection</h1>
          <p className="max-w-3xl text-sm text-slate-500">Thresholds, rolling Z-score and IsolationForest mark deviations for engineering investigation. They do not by themselves identify an equipment fault.</p>
        </div>
        <button className="btn-primary" onClick={detect}>Run detection</button>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      {note && <p className="text-sm">{note}</p>}
      <div className="card overflow-auto">
        <table className="w-full min-w-[860px] text-left text-sm">
          <thead className="text-slate-500"><tr><th className="p-3">Time</th><th>Parameter</th><th>Value</th><th>Limit</th><th>Method</th><th>Severity</th><th>Ack</th></tr></thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id} className="border-t border-slate-100 dark:border-white/10">
                <td className="p-3">{formatTime(item.timestamp)}</td>
                <td>{item.parameter_name}</td>
                <td className="font-mono">{formatValue(item.actual_value, 3)} {item.unit}</td>
                <td className="font-mono">{formatValue(item.threshold_value, 3)}</td>
                <td>{item.method}</td>
                <td><Badge value={item.severity} /></td>
                <td>{item.acknowledged ? item.acknowledged_by : <button className="btn-ghost" onClick={() => ack(item.id)}>Acknowledge</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card p-4">
        <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">Thresholds</h2><button className="btn-primary" onClick={save}>Save thresholds</button></div>
        <div className="overflow-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="text-slate-500"><tr><th>Parameter</th><th>On</th><th>Warn min</th><th>Warn max</th><th>Critical min</th><th>Critical max</th></tr></thead>
            <tbody>
              {thresholds.map((row, index) => (
                <tr key={row.parameter_key} className="border-t border-slate-100 dark:border-white/10">
                  <td className="py-2">{row.name}</td>
                  <td><input type="checkbox" checked={row.enabled} onChange={(event) => setThresholds((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, enabled: event.target.checked } : item))} /></td>
                  {(["warning_min", "warning_max", "critical_min", "critical_max"] as const).map((field) => (
                    <td key={field}><input className="field !w-24" value={row[field] ?? ""} onChange={(event) => setThresholds((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, [field]: event.target.value === "" ? null : Number(event.target.value) } : item))} /></td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
