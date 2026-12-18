import { useEffect, useState } from "react";
import { api } from "../services/api";
import { usePlant } from "../context/PlantContext";
import { byKey, categories, parameters, phaseColor } from "../config/parameters";
import { MetricCard } from "../components/metrics/MetricCard";
import { TrendChart } from "../components/charts/TrendChart";
import { Badge, ClockTimes, Empty, LayerRow, Skeleton } from "../components/common/Status";
import { toChart } from "../utils/charts";

const chartGroups = [
  ["v1n", "v2n", "v3n"],
  ["v12", "v23", "v31"],
  ["i1", "i2", "i3", "neutral_current"],
  ["total_kw", "total_kva", "total_kvar"],
  ["average_pf", "pf1", "pf2", "pf3"],
  ["frequency"],
  ["total_kwh", "total_kvah", "total_kvarh"],
  ["average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n"],
];

export function OverviewPage() {
  const { overview, loading } = usePlant();
  const [points, setPoints] = useState<{ timestamp: string; values: Record<string, number | null> }[]>([]);
  const zone = overview?.plant.timezone || "Asia/Kolkata";
  const reading = overview?.reading;

  useEffect(() => {
    let stopped = false;
    const load = () => {
      api.get("/api/dashboard/trends", { params: { range: "24h" } })
        .then((response) => { if (!stopped) setPoints(response.data.points || []); })
        .catch(() => { if (!stopped) setPoints([]); });
    };
    load();
    const timer = window.setInterval(load, 10000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [reading?.id]);

  if (loading && !overview) return <div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((item) => <Skeleton key={item} />)}</div>;
  const values = reading?.values || {};
  const chart = toChart(points, zone);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Plant energy overview</h1>
          <p className="text-sm text-slate-500">{overview?.plant.name} · 25 parameters · checks every 10 seconds</p>
          <ClockTimes updated={reading?.timestamp} zone={zone} align="left" />
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
          {(["R", "Y", "B", "N"] as const).map((mark) => (
            <span key={mark} className="inline-flex items-center gap-1.5 rounded-full bg-white px-2.5 py-1 dark:bg-[#16283A]">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: phaseColor[mark] }} />
              {mark === "N" ? "Neutral" : `Phase ${mark}`}
            </span>
          ))}
          <Badge value={overview?.mode || "unavailable"} />
        </div>
      </div>

      {categories.map((category) => {
        const items = parameters.filter((item) => item.category === category.id);
        return (
          <section key={category.id}>
            <div className="mb-3 flex items-baseline justify-between">
              <h2 className="text-lg font-bold">{category.name}</h2>
              <span className="text-xs text-slate-500">{items.length} {items.length === 1 ? "parameter" : "parameters"}</span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
              {items.map((item) => (
                <MetricCard
                  key={item.key}
                  param={item.key}
                  value={values[item.key] ?? null}
                  hint={item.key === "average_voltage_thd" ? "Calculated as (THD R + THD Y + THD B) / 3 when all three readings are present." : undefined}
                />
              ))}
            </div>
          </section>
        );
      })}

      <section className="grid gap-4 xl:grid-cols-2">
        {chartGroups.map((keys) => (
          <div key={keys.join()} className="card p-4">
            <h3 className="mb-2 font-semibold">{keys.map((key) => byKey[key].short).join(" · ")}</h3>
            <TrendChart data={chart} lines={keys.map((key) => ({ key, name: byKey[key].short, color: byKey[key].color, unit: byKey[key].unit }))} />
          </div>
        ))}
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="card p-4">
          <h2 className="mb-1 text-lg font-bold">System health</h2>
          {(overview?.system.layers || []).map((layer) => <LayerRow key={layer.name} {...layer} />)}
          {!overview?.system.hosted_database_connected && <p className="mt-3 text-xs text-slate-500">Hosted PostgreSQL at pg8001.site4now.net is not the active database until an administrator saves the password on Hosting & Database.</p>}
        </div>
        <div className="card p-4">
          <h2 className="mb-2 text-lg font-bold">Recent alerts</h2>
          {(overview?.alerts || []).length === 0 && <Empty title="No alerts" body="Threshold crossings, communication gaps and statistical deviations will appear here." />}
          {overview?.alerts.map((alert) => (
            <div key={alert.id} className="border-b border-slate-100 py-3 text-sm dark:border-white/10">
              <div className="flex items-center justify-between gap-2"><span className="font-semibold">{alert.parameter_name}</span><Badge value={alert.severity} /></div>
              <p className="mt-1 text-slate-600 dark:text-slate-300">{alert.message}</p>
              <p className="mt-1 text-xs text-slate-500">{alert.details}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
