import catalogue from "../../shared/parameters.json";

export type Parameter = {
  key: string;
  name: string;
  short: string;
  unit: string;
  category: string;
  precision: number;
  calculated: boolean;
  cumulative: boolean;
  chart: string;
  color: string;
  description: string;
  nominal: number | null;
};

export const parameters = catalogue.parameters as Parameter[];
export const categories = catalogue.categories;
export const byKey = Object.fromEntries(parameters.map((item) => [item.key, item]));
export const parameterKeys = parameters.map((item) => item.key);

const phaseMarks: Record<string, string[]> = {
  v1n: ["R"], v2n: ["Y"], v3n: ["B"],
  v12: ["R", "Y"], v23: ["Y", "B"], v31: ["B", "R"],
  i1: ["R"], i2: ["Y"], i3: ["B"], neutral_current: ["N"],
  pf1: ["R"], pf2: ["Y"], pf3: ["B"],
  thd_v1n: ["R"], thd_v2n: ["Y"], thd_v3n: ["B"],
};

export function phasesFor(key: string) {
  return phaseMarks[key] ?? [];
}

export const phaseColor: Record<string, string> = {
  R: "#DC3D3D",
  Y: "#D4A017",
  B: "#2F6FED",
  N: "#64748B",
};

export function formatValue(value: number | null | undefined, precision = 2) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toLocaleString("en-IN", { minimumFractionDigits: precision, maximumFractionDigits: precision });
}

export function formatTime(iso: string | null | undefined, timeZone = "Asia/Kolkata") {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", { timeZone, dateStyle: "medium", timeStyle: "medium" }).format(date);
}
