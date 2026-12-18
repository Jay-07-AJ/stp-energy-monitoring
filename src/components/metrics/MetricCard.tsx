import { byKey, formatValue, phaseColor, phasesFor } from "../../config/parameters";
import { NumberText } from "../common/Status";

export function PhaseMarks({ param }: { param: string }) {
  const marks = phasesFor(param);
  if (!marks.length) return null;
  return (
    <span className="inline-flex items-center gap-1">
      {marks.map((mark) => (
        <span key={mark} className="grid h-5 min-w-5 place-items-center rounded-md px-1 text-[10px] font-bold text-white" style={{ background: phaseColor[mark] }} title={mark === "N" ? "Neutral" : `Phase ${mark}`}>
          {mark}
        </span>
      ))}
    </span>
  );
}

export function MetricCard({ param, value, hint }: { param: string; value: number | null | undefined; hint?: string }) {
  const meta = byKey[param];
  return (
    <article className="card flex min-h-[132px] flex-col p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-mono text-sm font-semibold tracking-wide text-navy dark:text-white">{meta?.short || param}</span>
            <PhaseMarks param={param} />
          </div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{meta?.name || param}</div>
        </div>
        {meta?.calculated ? <span className="shrink-0 rounded-full bg-cyan/15 px-2 py-0.5 text-[10px] font-bold uppercase text-teal">Calculated</span> : null}
      </div>
      <div className="mt-auto flex items-end gap-2 pt-3">
        <NumberText value={value} precision={meta?.precision ?? 2} />
        <span className="mb-1 text-sm text-slate-500">{meta?.unit}</span>
      </div>
      {hint ? <div className="mt-2 text-xs text-slate-500">{hint}</div> : null}
    </article>
  );
}

export function Meter({ label, value, max, unit, precision }: { label: string; value: number | null; max: number; unit: string; precision: number }) {
  const width = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between text-sm font-semibold"><span>{label}</span><span className="font-mono">{value === null ? "—" : formatValue(value, precision)} {unit}</span></div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-white/10">
        <div className="h-full rounded-full bg-teal" style={{ width: `${width}%` }} />
      </div>
    </div>
  );
}
