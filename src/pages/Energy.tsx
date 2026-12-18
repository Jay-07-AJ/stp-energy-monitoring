import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorText } from "../services/api";
import { formatValue } from "../config/parameters";
import { useTheme } from "../context/ThemeContext";

type Row = { period: string; consumption: number };
type Report = {
  note: string;
  shift_message: string | null;
  registers: Record<string, { consumption: number; resets: number; gaps: number }>;
  demand: { peak_kw: number | null; mean_kw: number | null };
  daily: Row[];
  monthly: Row[];
  comparison: { previous_kwh: number; current_kwh: number; change_percent: number | null };
  power_series: { timestamp: string; values: Record<string, number | null> }[];
};

export function EnergyPage() {
  const { theme } = useTheme();
  const [range, setRange] = useState("7d");
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get("/api/energy/summary", { params: { range } }).then((response) => setReport(response.data)).catch((reason) => setError(errorText(reason)));
  }, [range]);
  const grid = theme === "dark" ? "#24364A" : "#E2E8F0";
  const demand = (report?.power_series || []).map((point) => ({ label: point.timestamp.slice(5, 16), kw: point.values.total_kw, kva: point.values.total_kva, kvar: point.values.total_kvar }));
  const donut = (report?.daily || []).slice(-7).map((row) => ({ name: row.period.slice(5), value: row.consumption }));
  const colors = ["#087E83", "#21B6C7", "#3D5A80", "#E6A23C", "#16A36A", "#486581", "#D64545"];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Energy consumption analytics</h1>
          <p className="max-w-3xl text-sm text-slate-500">{report?.note}</p>
        </div>
        <div className="flex gap-2">{["24h", "7d", "30d", "90d"].map((item) => <button key={item} className={range === item ? "btn-primary" : "btn-ghost"} onClick={() => setRange(item)}>{item}</button>)}</div>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      <section className="grid gap-3 md:grid-cols-3 xl:grid-cols-6">
        {[
          ["kWh", report?.registers.total_kwh.consumption],
          ["kVAh", report?.registers.total_kvah.consumption],
          ["kVArh", report?.registers.total_kvarh.consumption],
          ["Peak kW", report?.demand.peak_kw],
          ["Mean kW", report?.demand.mean_kw],
          ["vs previous", report?.comparison.change_percent],
        ].map(([label, value]) => (
          <article key={String(label)} className="card p-4"><div className="text-xs uppercase text-slate-500">{label}</div><div className="mt-2 font-mono text-xl">{formatValue(value as number | null, 2)}{label === "vs previous" && value != null ? "%" : ""}</div></article>
        ))}
      </section>
      {report?.shift_message && <div className="card p-4 text-sm">{report.shift_message}</div>}
      <div className="grid gap-4 xl:grid-cols-2">
        <div className="card p-4"><h2 className="mb-2 font-semibold">Daily active energy</h2><ResponsiveContainer width="100%" height={260}><BarChart data={report?.daily || []}><CartesianGrid stroke={grid} /><XAxis dataKey="period" hide /><YAxis /><Tooltip /><Bar dataKey="consumption" fill="#087E83" /></BarChart></ResponsiveContainer></div>
        <div className="card p-4"><h2 className="mb-2 font-semibold">Monthly active energy</h2><ResponsiveContainer width="100%" height={260}><BarChart data={report?.monthly || []}><CartesianGrid stroke={grid} /><XAxis dataKey="period" /><YAxis /><Tooltip /><Bar dataKey="consumption" fill="#21B6C7" /></BarChart></ResponsiveContainer></div>
        <div className="card p-4"><h2 className="mb-2 font-semibold">Power demand</h2><ResponsiveContainer width="100%" height={260}><LineChart data={demand}><CartesianGrid stroke={grid} /><XAxis dataKey="label" minTickGap={24} /><YAxis /><Tooltip /><Legend /><Line dataKey="kw" name="kW" stroke="#087E83" dot={false} /><Line dataKey="kva" name="kVA" stroke="#21B6C7" dot={false} /><Line dataKey="kvar" name="kVAr" stroke="#E6A23C" dot={false} /></LineChart></ResponsiveContainer></div>
        <div className="card p-4"><h2 className="mb-2 font-semibold">Daily share of active energy</h2><ResponsiveContainer width="100%" height={260}><PieChart><Pie data={donut} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85}>{donut.map((row, index) => <Cell key={row.name} fill={colors[index % colors.length]} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer></div>
      </div>
      <p className="text-xs text-slate-500">Register resets excluded: kWh {report?.registers.total_kwh.resets ?? 0}, gaps flagged: {report?.registers.total_kwh.gaps ?? 0}. Phase kW is not shown because the meter mapping provides totals only.</p>
    </div>
  );
}
