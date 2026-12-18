import { useEffect, useState } from "react";
import { api, errorText } from "../services/api";
import { byKey, formatValue } from "../config/parameters";
import { TrendChart } from "../components/charts/TrendChart";
import { toChart } from "../utils/charts";
import { usePlant } from "../context/PlantContext";

const tabs = [
  ["voltage", "/api/analysis/voltage", ["v1n", "v2n", "v3n", "v12", "v23", "v31"]],
  ["current", "/api/analysis/current", ["i1", "i2", "i3", "neutral_current"]],
  ["power", "/api/analysis/power", ["total_kw", "total_kva", "total_kvar"]],
  ["power factor", "/api/analysis/power-factor", ["average_pf", "pf1", "pf2", "pf3"]],
  ["power quality", "/api/analysis/power-quality", ["average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n"]],
] as const;

export function AnalysisPage() {
  const { overview } = usePlant();
  const [tab, setTab] = useState(0);
  const [body, setBody] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const zone = overview?.plant.timezone || "Asia/Kolkata";

  useEffect(() => {
    api.get(tabs[tab][1], { params: { range: "24h" } }).then((response) => setBody(response.data)).catch((reason) => setError(errorText(reason)));
  }, [tab]);

  const series = (body?.series as { timestamp: string; values: Record<string, number | null> }[]) || [];
  const method = (body?.method || {}) as Record<string, string>;
  const latest = (body?.latest || {}) as Record<string, unknown>;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Electrical parameter analysis</h1>
      <div className="flex flex-wrap gap-2">{tabs.map((item, index) => <button key={item[0]} className={tab === index ? "btn-primary" : "btn-ghost"} onClick={() => setTab(index)}>{item[0]}</button>)}</div>
      {error && <p className="text-sm text-crit">{error}</p>}
      <div className="card space-y-2 p-4 text-sm text-slate-600 dark:text-slate-300">
        {Object.entries(method).map(([key, value]) => <p key={key}><strong className="text-navy dark:text-white">{key}: </strong>{value}</p>)}
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        {Object.entries(latest).filter(([, value]) => typeof value === "number" || value === null).map(([key, value]) => (
          <article key={key} className="card p-4"><div className="text-xs uppercase text-slate-500">{key.replaceAll("_", " ")}</div><div className="mt-2 font-mono text-xl">{formatValue(value as number | null, 3)}</div></article>
        ))}
      </div>
      {tab === 0 && latest.deviation_ln ? (
        <div className="card p-4 text-sm">Phase-to-neutral deviation from nominal: {Object.entries(latest.deviation_ln as Record<string, number | null>).map(([key, value]) => `${byKey[key].short} ${formatValue(value, 2)}%`).join(" · ")}</div>
      ) : null}
      {tab === 1 && latest.distribution ? <div className="card p-4 text-sm">{(latest.distribution as { note?: string }).note}</div> : null}
      <div className="card p-4">
        <TrendChart data={toChart(series, zone)} lines={tabs[tab][2].map((key) => ({ key, name: byKey[key].short, color: byKey[key].color, unit: byKey[key].unit }))} />
      </div>
    </div>
  );
}
