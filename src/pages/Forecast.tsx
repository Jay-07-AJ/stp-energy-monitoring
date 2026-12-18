import { useEffect, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorText } from "../services/api";
import { byKey, formatValue, parameters } from "../config/parameters";
import { Badge } from "../components/common/Status";

type Result = {
  reliable: boolean;
  message: string;
  model: string;
  samples: number;
  metrics: { mae: number | null; rmse: number | null; r2: number | null; train_samples: number; test_samples: number };
  predictions: { timestamp: string; predicted: number; lower: number; upper: number }[];
  actual_tail?: { timestamp: string; actual: number }[];
};

export function ForecastPage() {
  const targets = parameters.filter((item) => ["total_kw", "total_kwh", "i1", "average_pf", "frequency"].includes(item.key));
  const [target, setTarget] = useState("total_kw");
  const [model, setModel] = useState("linear");
  const [horizon, setHorizon] = useState("24h");
  const [result, setResult] = useState<Result | null>(null);
  const [history, setHistory] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function loadHistory() {
    api.get("/api/predict/history").then((response) => setHistory(response.data.items || []));
  }
  useEffect(loadHistory, []);

  async function run() {
    setBusy(true); setError("");
    try {
      const response = await api.post("/api/predict", { target, model, horizon });
      setResult(response.data);
      loadHistory();
    } catch (reason) { setError(errorText(reason)); }
    finally { setBusy(false); }
  }

  const meta = byKey[target];
  const chart = [
    ...(result?.actual_tail || []).map((row) => ({ label: row.timestamp.slice(5, 16), actual: row.actual })),
    ...(result?.predictions || []).map((row) => ({ label: row.timestamp.slice(5, 16), predicted: row.predicted, lower: row.lower, upper: row.upper })),
  ];

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">AI prediction and forecasting</h1>
      <p className="max-w-3xl text-sm text-slate-500">Models train on a chronological 80/20 split. Time order is never shuffled. A forecast is marked reliable only when the holdout is large enough.</p>
      <div className="flex flex-wrap gap-2">
        <select className="field !w-auto" value={target} onChange={(event) => setTarget(event.target.value)}>{targets.map((item) => <option key={item.key} value={item.key}>{item.name}</option>)}</select>
        <select className="field !w-auto" value={model} onChange={(event) => setModel(event.target.value)}>
          <option value="linear">LinearRegression</option>
          <option value="random_forest">RandomForestRegressor</option>
          <option value="gradient_boosting">GradientBoostingRegressor</option>
        </select>
        {["1h", "6h", "24h", "7d"].map((item) => <button key={item} className={horizon === item ? "btn-primary" : "btn-ghost"} onClick={() => setHorizon(item)}>{item}</button>)}
        <button className="btn-primary" disabled={busy} onClick={run}>{busy ? "Training" : "Train and forecast"}</button>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      {result && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2"><span className="text-sm font-semibold">{result.reliable ? "Reliable holdout" : "Indicative only"}</span> <span className="text-sm">{result.reliable ? "Holdout supports this forecast" : "Not reliable"} · {result.model} · {result.samples} feature rows</span></div>
          <p className="text-sm text-slate-600 dark:text-slate-300">{result.message}</p>
          <div className="grid gap-3 md:grid-cols-3">
            <article className="card p-4">MAE {formatValue(result.metrics.mae, meta.precision)} {meta.unit}</article>
            <article className="card p-4">RMSE {formatValue(result.metrics.rmse, meta.precision)} {meta.unit}</article>
            <article className="card p-4">R² {result.metrics.r2 === null ? "N/A" : formatValue(result.metrics.r2, 3)} · test {result.metrics.test_samples}</article>
          </div>
          {result.predictions.length > 0 && (
            <div className="card p-4">
              <ResponsiveContainer width="100%" height={300}>
                <ComposedChart data={chart}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="label" minTickGap={24} />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area dataKey="upper" stroke="none" fill="#21B6C7" fillOpacity={0.15} name="Upper band" />
                  <Area dataKey="lower" stroke="none" fill="#ffffff" fillOpacity={0} name="Lower band" />
                  <Line dataKey="actual" stroke="#102A43" dot={false} name="Actual" />
                  <Line dataKey="predicted" stroke="#087E83" dot={false} name="Predicted" />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}
      <div className="card overflow-auto p-4">
        <h2 className="mb-2 font-semibold">Training history</h2>
        <table className="w-full text-left text-sm"><thead><tr className="text-slate-500"><th>When</th><th>Target</th><th>Model</th><th>Samples</th><th>R²</th><th>Reliable</th></tr></thead>
          <tbody>{history.map((row) => <tr key={String(row.id)} className="border-t border-slate-100 dark:border-white/10"><td>{String(row.created_at).slice(0, 16)}</td><td>{String(row.target)}</td><td>{String(row.model)}</td><td>{String(row.samples)}</td><td>{row.r2 == null ? "—" : formatValue(Number(row.r2), 3)}</td><td>{row.reliable ? "yes" : "no"}</td></tr>)}</tbody>
        </table>
      </div>
    </div>
  );
}
