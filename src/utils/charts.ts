export function toChart(points: { timestamp: string; values: Record<string, number | null> }[], zone: string) {
  return points.map((point) => ({
    label: new Intl.DateTimeFormat("en-IN", { timeZone: zone, month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(point.timestamp)),
    timestamp: point.timestamp,
    ...point.values,
  })) as Record<string, string | number | null>[];
}
