import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity, Bell, Brain, ChevronsLeft, ChevronsRight, Database, Download, FileText, Gauge, History,
  LayoutDashboard, Maximize, Moon, Radio, Settings, Sun, Waves, X, Zap,
} from "lucide-react";
import { usePlant } from "../../context/PlantContext";
import { useTheme } from "../../context/ThemeContext";
import { formatTime } from "../../config/parameters";
import { Badge, ClockTimes, LiveLamp } from "../common/Status";

const links = [
  ["/overview", "Overview Dashboard", LayoutDashboard],
  ["/live", "Live Electrical Monitoring", Activity],
  ["/analysis", "Electrical Parameter Analysis", Gauge],
  ["/energy", "Energy Consumption Analytics", Zap],
  ["/forecast", "AI Prediction & Forecasting", Brain],
  ["/anomalies", "Anomaly Detection", Bell],
  ["/history", "Historical Data", History],
  ["/reports", "Reports & PDF Generation", FileText],
  ["/export", "Dataset Download", Download],
  ["/hosting", "Hosting & Database", Database],
  ["/architecture", "Project Information & Architecture", Radio],
  ["/settings", "Settings", Settings],
] as const;

export function Shell() {
  const { overview, connected } = usePlant();
  const { theme, toggle } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [notes, setNotes] = useState(false);
  const location = useLocation();
  const reading = overview?.reading;
  const zone = overview?.plant.timezone || "Asia/Kolkata";
  const meter = reading?.links.meter || "unknown";
  const lora = reading?.links.lora || "unknown";
  const simulated = overview?.mode === "simulated";
  const width = collapsed ? "w-20" : "w-72";
  const offset = collapsed ? "ml-20" : "ml-72";

  return (
    <div className="h-screen overflow-hidden bg-canvas dark:bg-ink">
      <aside className={`fixed inset-y-0 left-0 z-40 flex h-screen flex-col bg-navy text-slate-100 transition-[width] duration-200 ${width}`}>
        <div className="flex items-center gap-3 px-4 py-5">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-teal text-white"><Waves size={18} /></div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-bold leading-tight">STP Energy</div>
              <div className="text-[11px] text-cyan">Monitoring System</div>
            </div>
          )}
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto px-2 pb-4">
          {links.map(([to, label, Icon]) => (
            <NavLink
              key={to}
              to={to}
              title={label}
              className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm ${isActive ? "bg-white/15 text-white" : "text-slate-300 hover:bg-white/5"}`}
            >
              <Icon size={18} className="shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>
        <button
          type="button"
          className={`m-3 inline-flex items-center justify-center gap-2 rounded-xl border border-white/15 py-2.5 text-xs font-semibold text-white hover:bg-white/10 ${collapsed ? "flex-col px-1" : "px-3"}`}
          onClick={() => setCollapsed((value) => !value)}
        >
          {collapsed ? <ChevronsRight size={16} /> : <ChevronsLeft size={16} />}
          <span>{collapsed ? "Expand" : "Close"}</span>
        </button>
      </aside>

      <div className={`flex h-screen flex-col overflow-y-auto transition-[margin] duration-200 ${offset}`}>
        <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 px-4 py-3 backdrop-blur dark:border-white/10 dark:bg-[#101C2C]/90">
          <div className="flex flex-wrap items-center gap-3">
            <div className="min-w-0">
              <div className="truncate text-sm font-bold">{overview?.plant.name || "Sewage Treatment Plant"}</div>
              <div className="truncate text-xs text-slate-500">{overview?.plant.code} · {overview?.plant.location}</div>
            </div>
            <div className="ml-auto flex flex-wrap items-center gap-2">
              <LiveLamp mode={overview?.mode || "unavailable"} />
              <span className="hidden items-center gap-1 text-xs md:inline-flex">LoRa <Badge value={simulated ? "simulated" : overview?.mode === "offline" ? "down" : lora} /></span>
              <span className="hidden items-center gap-1 text-xs md:inline-flex">Meter <Badge value={simulated ? "simulated" : overview?.mode === "offline" ? "down" : meter} /></span>
              <span className="hidden items-center gap-1 text-xs lg:inline-flex">API <Badge value={connected ? "up" : "down"} /></span>
              <ClockTimes updated={reading?.timestamp} zone={zone} />
              <button className="btn-ghost !px-2" onClick={() => setNotes(true)} title="Notifications"><Bell size={16} /></button>
              <button className="btn-ghost !px-2" onClick={toggle} title="Theme">{theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}</button>
              <button className="btn-ghost !px-2" onClick={() => document.documentElement.requestFullscreen?.()} title="Full screen"><Maximize size={16} /></button>
            </div>
          </div>
        </header>
        <main className="flex-1 px-4 py-5 lg:px-6">
          {simulated && <div className="mb-4 rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm">Simulated dataset. These values are generated for demonstration and are not live meter readings.</div>}
          {overview?.mode === "unavailable" && <div className="mb-4 rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm dark:border-white/10 dark:bg-[#16283A]">No telemetry has been received. The dashboard will not invent live meter values.</div>}
          {(overview?.mode === "offline" || overview?.mode === "stale") && <div className="mb-4 rounded-xl border border-crit/30 bg-crit/10 px-4 py-3 text-sm">The transmitter link is offline. No new packet has reached this computer in the last 10 seconds, so the last saved values are not live.</div>}
          <motion.div key={location.pathname} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
            <Outlet />
          </motion.div>
        </main>
        <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-white/10">
          <span>STP Energy Monitoring System · v{overview?.system.version || "1.0.0"}</span>
          <span>Database {overview?.system.database_ok ? "connected" : "unavailable"} · {overview?.system.hosted_database_connected ? "hosted PostgreSQL" : "local database"}</span>
          <span>Data updated {reading ? formatTime(reading.timestamp, zone) : "—"} · © {new Date().getFullYear()} STP Energy Monitoring</span>
        </footer>
      </div>

      {notes && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-navy/50 p-4" onClick={() => setNotes(false)}>
          <div className="card max-h-[70vh] w-full max-w-lg overflow-auto p-5" onClick={(event) => event.stopPropagation()}>
            <div className="mb-3 flex items-center justify-between"><h2 className="text-lg font-bold">Recent alerts</h2><button onClick={() => setNotes(false)}><X /></button></div>
            {(overview?.alerts || []).length === 0 && <p className="text-sm text-slate-500">No stored alerts.</p>}
            {overview?.alerts.map((alert) => (
              <div key={alert.id} className="border-b border-slate-100 py-3 text-sm dark:border-white/10">
                <div className="flex items-center justify-between"><strong>{alert.parameter_name}</strong><Badge value={alert.severity} /></div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{alert.message}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
