import { useEffect, useState } from "react";
import Papa from "papaparse";
import { api, errorText } from "../services/api";
import { byKey, formatTime, formatValue, parameters } from "../config/parameters";
import { Badge, ClockTimes } from "../components/common/Status";
import type { Reading } from "../types";

export function HistoryPage() {
  const [range, setRange] = useState("24h");
  const [parameter, setParameter] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("timestamp");
  const [direction, setDirection] = useState("desc");
  const [total, setTotal] = useState(0);
  const [items, setItems] = useState<Reading[]>([]);
  const [picked, setPicked] = useState<Reading | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let stopped = false;
    const load = () => {
      const params: Record<string, string | number> = { range, page, page_size: 25, sort, direction };
      if (parameter) params.parameter = parameter;
      if (q) params.q = q;
      api.get("/api/telemetry/history", { params })
        .then((response) => { if (!stopped) { setItems(response.data.items); setTotal(response.data.total); setError(""); } })
        .catch((reason) => { if (!stopped) setError(errorText(reason)); });
    };
    load();
    const timer = window.setInterval(load, 10000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [range, parameter, q, page, sort, direction]);

  function exportSelected() {
    const rows = items.filter((item) => selected.includes(item.id)).map((item) => ({ timestamp: item.timestamp, quality: item.data_quality_status, origin: item.origin, ...item.values }));
    const blob = new Blob([Papa.unparse(rows)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "selected-history.csv"; link.click();
    URL.revokeObjectURL(url);
  }

  const columns = ["v1n", "v2n", "v3n", "i1", "i2", "i3", "total_kw", "average_pf", "frequency", "total_kwh", "average_voltage_thd"];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Historical data</h1>
          <p className="text-sm text-slate-500">A row is stored only when a new meter packet arrives. This list reloads every 10 seconds.</p>
        </div>
        <ClockTimes updated={items[0]?.timestamp} zone="Asia/Kolkata" />
      </div>
      <div className="flex flex-wrap gap-2">
        {["1h", "24h", "7d", "30d"].map((item) => <button key={item} className={range === item ? "btn-primary" : "btn-ghost"} onClick={() => { setRange(item); setPage(1); }}>{item}</button>)}
        <select className="field !w-auto" value={parameter} onChange={(event) => { setParameter(event.target.value); setPage(1); }}><option value="">All parameters</option>{parameters.map((item) => <option key={item.key} value={item.key}>{item.name}</option>)}</select>
        <input className="field !w-48" placeholder="Search device" value={q} onChange={(event) => { setQ(event.target.value); setPage(1); }} />
        <button className="btn-ghost" onClick={exportSelected}>Export selected</button>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      <div className="card overflow-auto">
        <table className="w-full min-w-[1100px] text-left text-xs">
          <thead className="text-slate-500"><tr>
            <th className="p-2"></th>
            <th className="cursor-pointer p-2" onClick={() => { setSort("timestamp"); setDirection(direction === "asc" ? "desc" : "asc"); }}>Timestamp</th>
            <th>Quality</th>
            {columns.map((key) => <th key={key} className="p-2">{byKey[key].short}</th>)}
          </tr></thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id} className="border-t border-slate-100 dark:border-white/10" onClick={() => setPicked(item)}>
                <td className="p-2" onClick={(event) => event.stopPropagation()}><input type="checkbox" checked={selected.includes(item.id)} onChange={() => setSelected((current) => current.includes(item.id) ? current.filter((id) => id !== item.id) : [...current, item.id])} /></td>
                <td className="p-2">{formatTime(item.timestamp)}</td>
                <td><Badge value={item.stored_quality || item.data_quality_status} /></td>
                {columns.map((key) => <td key={key} className="p-2 font-mono">{item.values[key] === null ? "—" : formatValue(item.values[key], byKey[key].precision)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center gap-2 text-sm"><button className="btn-ghost" disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(total / 25))}</span><button className="btn-ghost" disabled={page * 25 >= total} onClick={() => setPage((value) => value + 1)}>Next</button></div>
      {picked && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-navy/50 p-4" onClick={() => setPicked(null)}>
          <div className="card max-h-[80vh] w-full max-w-3xl overflow-auto p-5" onClick={(event) => event.stopPropagation()}>
            <h2 className="text-lg font-bold">Record {picked.id}</h2>
            <p className="text-sm text-slate-500">{formatTime(picked.timestamp)} · {picked.device_id} · seq {picked.sequence_number} · {picked.origin}</p>
            <div className="mt-3 grid gap-2 md:grid-cols-3">{parameters.map((item) => <div key={item.key} className="text-sm"><span className="text-slate-500">{item.short}</span> <span className="font-mono">{formatValue(picked.values[item.key], item.precision)} {item.unit}</span>{item.calculated ? " · calculated" : ""}{picked.values[item.key] === null ? " · missing" : ""}</div>)}</div>
            <button className="btn-ghost mt-4" onClick={() => setPicked(null)}>Close</button>
          </div>
        </div>
      )}
    </div>
  );
}
