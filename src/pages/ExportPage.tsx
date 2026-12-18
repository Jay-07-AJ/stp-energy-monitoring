import { useState } from "react";
import Papa from "papaparse";
import { api, errorText } from "../services/api";
import { parameters } from "../config/parameters";

export function ExportPage() {
  const [range, setRange] = useState("24h");
  const [selected, setSelected] = useState<string[]>(parameters.map((item) => item.key));
  const [error, setError] = useState("");

  function params() {
    return { range, parameters: selected.join(",") };
  }

  async function download(kind: "csv" | "json") {
    setError("");
    try {
      if (kind === "csv") {
        const response = await api.get("/api/export/csv", { params: params(), responseType: "blob" });
        const url = URL.createObjectURL(response.data);
        const link = document.createElement("a");
        link.href = url; link.download = "stp-telemetry.csv"; link.click();
        URL.revokeObjectURL(url);
        return;
      }
      const response = await api.get("/api/export/json", { params: params() });
      const rows = response.data.items.map((item: { timestamp: string; data_quality_status: string; origin: string; values: Record<string, number | null> }) => ({
        timestamp: item.timestamp, quality: item.data_quality_status, origin: item.origin, ...item.values,
      }));
      const blob = new Blob([Papa.unparse(rows)], { type: "text/csv" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = "stp-telemetry-excel.csv"; link.click();
      URL.revokeObjectURL(url);
      const jsonBlob = new Blob([JSON.stringify(response.data, null, 2)], { type: "application/json" });
      const jsonUrl = URL.createObjectURL(jsonBlob);
      const jsonLink = document.createElement("a");
      jsonLink.href = jsonUrl; jsonLink.download = "stp-telemetry.json"; jsonLink.click();
      URL.revokeObjectURL(jsonUrl);
    } catch (reason) { setError(errorText(reason)); }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Dataset download</h1>
      <p className="text-sm text-slate-500">Exports include timestamps, engineering units in the header, and data-quality status. Missing measurements stay blank.</p>
      <div className="flex flex-wrap gap-2">{["1h", "24h", "7d", "30d"].map((item) => <button key={item} className={range === item ? "btn-primary" : "btn-ghost"} onClick={() => setRange(item)}>{item}</button>)}</div>
      <div className="card grid gap-2 p-4 md:grid-cols-3">
        {parameters.map((item) => (
          <label key={item.key} className="text-sm"><input className="mr-2" type="checkbox" checked={selected.includes(item.key)} onChange={() => setSelected((current) => current.includes(item.key) ? current.filter((key) => key !== item.key) : [...current, item.key])} />{item.name} ({item.unit || "ratio"})</label>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="btn-primary" onClick={() => download("csv")}>Download CSV</button>
        <button className="btn-ghost" onClick={() => download("json")}>Download JSON and Excel CSV</button>
        <button className="btn-ghost" onClick={() => setSelected(parameters.map((item) => item.key))}>Select all 25</button>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
    </div>
  );
}
