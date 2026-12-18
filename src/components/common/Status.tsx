import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { formatTime } from "../../config/parameters";

const tone: Record<string, string> = {
  live: "bg-ok/15 text-ok",
  online: "bg-ok/15 text-ok",
  simulated: "bg-warn/15 text-warn",
  stale: "bg-crit/15 text-crit",
  offline: "bg-crit/15 text-crit",
  partial: "bg-warn/15 text-warn",
  invalid: "bg-crit/15 text-crit",
  unavailable: "bg-slate-200 text-slate-600 dark:bg-white/10 dark:text-slate-300",
  historical: "bg-cyan/15 text-teal",
  up: "bg-ok/15 text-ok",
  down: "bg-crit/15 text-crit",
  unknown: "bg-warn/15 text-warn",
  not_configured: "bg-slate-200 text-slate-600 dark:bg-white/10 dark:text-slate-300",
};

export function Badge({ value }: { value: string }) {
  const key = value === "live" ? "online" : (value || "unknown");
  return <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide ${tone[key] || tone.unknown}`}>{key.replaceAll("_", " ")}</span>;
}

export function ClockTimes({ updated, zone = "Asia/Kolkata", align = "right" }: { updated?: string | null; zone?: string; align?: "left" | "right" }) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return (
    <div className={`${align === "left" ? "text-left" : "text-right"} text-xs leading-5 text-slate-500`}>
      <div>Current time <span className="font-mono text-navy dark:text-white">{formatTime(now.toISOString(), zone)}</span></div>
      <div>Data updated <span className="font-mono text-navy dark:text-white">{formatTime(updated, zone)}</span></div>
    </div>
  );
}

export function LiveLamp({ mode }: { mode: string }) {
  const live = mode === "live";
  return (
    <span className="inline-flex items-center gap-2 text-sm font-semibold">
      <span className={`h-2.5 w-2.5 rounded-full ${live ? "bg-ok" : mode === "simulated" ? "bg-warn" : mode === "stale" || mode === "offline" || mode === "down" ? "bg-crit" : "bg-slate-400"} ${live ? "animate-pulse" : ""}`} />
      <Badge value={mode === "live" ? "live" : mode || "unavailable"} />
    </span>
  );
}

export function LayerRow({ name, state, simulated, detail }: { name: string; state: string; simulated?: boolean; detail?: string }) {
  const shown = simulated ? "simulated" : state;
  return (
    <div className="flex items-start justify-between gap-3 border-b border-slate-100 py-3 last:border-0 dark:border-white/10" title={detail}>
      <div>
        <div className="text-sm font-semibold">{name}</div>
        {detail ? <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{detail}</div> : null}
      </div>
      <Badge value={shown} />
    </div>
  );
}

export function Empty({ title, body }: { title: string; body: string }) {
  return (
    <div className="card p-8 text-center">
      <div className="text-base font-semibold">{title}</div>
      <p className="mx-auto mt-2 max-w-xl text-sm text-slate-500 dark:text-slate-400">{body}</p>
    </div>
  );
}

export function Skeleton() {
  return <div className="card h-28 animate-pulse bg-slate-100 dark:bg-white/5" />;
}

export function NumberText({ value, precision }: { value: number | null | undefined; precision: number }) {
  const text = value === null || value === undefined || Number.isNaN(value) ? "—" : value.toLocaleString("en-IN", { minimumFractionDigits: precision, maximumFractionDigits: precision });
  return <motion.span key={text} initial={{ opacity: 0.4 }} animate={{ opacity: 1 }} className="font-mono text-2xl font-semibold tracking-tight">{text}</motion.span>;
}
