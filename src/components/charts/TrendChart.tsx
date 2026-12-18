import { Brush, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTheme } from "../../context/ThemeContext";

type LineDef = { key: string; name: string; color: string; unit?: string };

export function TrendChart({ data, lines, height = 260 }: { data: Record<string, unknown>[]; lines: LineDef[]; height?: number }) {
  const { theme } = useTheme();
  const grid = theme === "dark" ? "#24364A" : "#E2E8F0";
  const text = theme === "dark" ? "#CBD5E1" : "#486581";
  if (!data.length) return <div className="flex h-40 items-center justify-center text-sm text-slate-500">No samples in this window.</div>;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" />
        <XAxis dataKey="label" tick={{ fill: text, fontSize: 11 }} minTickGap={28} />
        <YAxis tick={{ fill: text, fontSize: 11 }} width={56} />
        <Tooltip contentStyle={{ background: theme === "dark" ? "#16283A" : "#fff", borderRadius: 12, borderColor: grid }} />
        <Legend />
        <Brush dataKey="label" height={18} stroke="#087E83" travellerWidth={8} />
        {lines.map((line) => (
          <Line key={line.key} type="monotone" dataKey={line.key} name={`${line.name}${line.unit ? ` (${line.unit})` : ""}`} stroke={line.color} dot={false} strokeWidth={2} connectNulls={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
