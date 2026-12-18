import { useEffect, useMemo, useState } from "react";
import Papa from "papaparse";
import { api, errorText } from "../services/api";
import { byKey, categories, formatValue, parameters } from "../config/parameters";
import { TrendChart } from "../components/charts/TrendChart";
import { Badge } from "../components/common/Status";
import { toChart } from "../utils/charts";
import { usePlant } from "../context/PlantContext";

const ranges = ["1h", "6h", "12h", "24h", "7d"];

export function LivePage() {
  const { overview } = usePlant();
  const zone = overview?.plant.timezone || "Asia/Kolkata";
  const [category, setCategory] = useState("voltage");
  const [selected, setSelected] = useState<string[]>(["v1n", "v2n", "v3n"]);
  const [range, setRange] = useState("1h");
  const [custom, setCustom] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [paused, setPaused] = useState(false);
  const [payload, setPayload] = useState<{ points: { timestamp: string; values: Record<string, number | null> }[]; stats: Record<string, { min: number | null; max: number | null; avg: number | null }> } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const keys = parameters.filter((item) => item.category === category).map((item) => item.key);
    setSelected(keys.slice(0, 4));
  }, [category]);

  useEffect(() => {
    if (paused || selected.length === 0) return;
    let stopped = false;
    const load = () => {
      const params: Record<string, string> = { parameters: selected.join(","), max_points: "500" };
      if (custom && start && end) { params.start = new Date(start).toISOString(); params.end = new Date(end).toISOString(); }
      else params.range = range;
      api.get("/api/dashboard/trends", { params })
        .then((response) => { if (!stopped) setPayload(response.data); })
        .catch((reason) => { if (!stopped) setError(errorText(reason)); });
    };
    load();
    const timer = window.setInterval(load, 10000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [selected, range, custom, start, end, paused, overview?.reading?.id]);

  const chart = useMemo(() => toChart(payload?.points || [], zone), [payload, zone]);

  function exportCsv() {
    const rows = chart.map((row) => {
      const copy: Record<string, unknown> = { timestamp: row.timestamp };
      selected.forEach((key) => { copy[`${key}_${byKey[key].unit}`] = row[key]; });
      return copy;
    });
    const blob = new Blob([Papa.unparse(rows)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "live-parameters.csv"; link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Live electrical monitoring</h1>
          <p className="text-sm text-slate-500">All 25 parameters, grouped by engineering category.</p>
        </div>
        <button className="btn-ghost" onClick={() => setPaused((value) => !value)}>{paused ? "Resume" : "Pause"}</button>
      </div>
      <div className="flex flex-wrap gap-2">
        {categories.map((item) => <button key={item.id} className={category === item.id ? "btn-primary" : "btn-ghost"} onClick={() => setCategory(item.id)}>{item.name}</button>)}
      </div>
      <div className="flex flex-wrap gap-2">
        {ranges.map((item) => <button key={item} className={!custom && range === item ? "btn-primary" : "btn-ghost"} onClick={() => { setCustom(false); setRange(item); }}>{item}</button>)}
        <button className={custom ? "btn-primary" : "btn-ghost"} onClick={() => setCustom(true)}>Custom</button>
        {custom && <><input className="field !w-auto" type="datetime-local" value={start} onChange={(event) => setStart(event.target.value)} /><input className="field !w-auto" type="datetime-local" value={end} onChange={(event) => setEnd(event.target.value)} /></>}
        <button className="btn-ghost" onClick={exportCsv}>Export chart</button>
      </div>
      <div className="flex flex-wrap gap-3 text-sm">
        {parameters.filter((item) => item.category === category).map((item) => (
          <label key={item.key} className="inline-flex items-center gap-2"><input type="checkbox" checked={selected.includes(item.key)} onChange={() => setSelected((current) => current.includes(item.key) ? current.filter((key) => key !== item.key) : [...current, item.key])} />{item.short}{item.calculated ? " (calculated)" : ""}</label>
        ))}
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {selected.map((key) => {
          const stat = payload?.stats?.[key];
          const current = overview?.reading?.values[key];
          return (
            <article key={key} className="card p-4 text-sm">
              <div className="flex items-center justify-between"><strong>{byKey[key].name}</strong>{byKey[key].calculated && <Badge value="calculated" />}</div>
              <div className="mt-2 font-mono text-xl">{formatValue(current, byKey[key].precision)} {byKey[key].unit}</div>
              <p className="mt-2 text-xs text-slate-500">Min {formatValue(stat?.min, byKey[key].precision)} · Max {formatValue(stat?.max, byKey[key].precision)} · Avg {formatValue(stat?.avg, byKey[key].precision)}</p>
              <p className="text-xs text-slate-500">{byKey[key].description}</p>
            </article>
          );
        })}
      </div>
      <div className="card p-4">
        <TrendChart data={chart} lines={selected.map((key) => ({ key, name: byKey[key].short, color: byKey[key].color, unit: byKey[key].unit }))} height={320} />
      </div>
    </div>
  );
}
