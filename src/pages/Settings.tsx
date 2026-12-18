import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { api, errorText } from "../services/api";
import { useTheme } from "../context/ThemeContext";
import { useState } from "react";

const schema = z.object({
  plant_name: z.string().min(1),
  plant_location: z.string().min(1),
  plant_code: z.string().min(1),
  timezone: z.string().min(1),
  date_format: z.string().min(1),
  refresh_seconds: z.coerce.number().min(2).max(120),
  stale_seconds: z.coerce.number().min(10).max(3600),
  retention_days: z.coerce.number().min(7).max(3650),
  nominal_voltage_ln: z.coerce.number().positive(),
  nominal_voltage_ll: z.coerce.number().positive(),
  ml_model: z.enum(["linear", "random_forest", "gradient_boosting"]),
  forecast_horizon: z.enum(["1h", "6h", "24h", "7d"]),
  animation_enabled: z.boolean(),
  theme: z.enum(["light", "dark"]),
  report_period: z.enum(["daily", "weekly", "monthly"]),
  csv_delimiter: z.enum([",", ";", "\t"]),
  expected_sample_seconds: z.coerce.number().min(1).max(3600),
  shifts_configured: z.boolean(),
  shift_a: z.string(),
  shift_b: z.string(),
  shift_c: z.string(),
});

type FormValues = z.infer<typeof schema>;

export function SettingsPage() {
  const { setMotion } = useTheme();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      plant_name: "", plant_location: "", plant_code: "", timezone: "Asia/Kolkata", date_format: "DD MMM YYYY HH:mm",
      refresh_seconds: 10, stale_seconds: 60, retention_days: 365, nominal_voltage_ln: 230, nominal_voltage_ll: 400,
      ml_model: "linear", forecast_horizon: "24h", animation_enabled: true, theme: "light", report_period: "daily",
      csv_delimiter: ",", expected_sample_seconds: 10, shifts_configured: false, shift_a: "06:00-14:00", shift_b: "14:00-22:00", shift_c: "22:00-06:00",
    },
  });

  useEffect(() => {
    api.get("/api/settings").then((response) => {
      const shifts = response.data.shifts || [];
      form.reset({
        ...response.data,
        shift_a: shifts[0] ? `${shifts[0].start}-${shifts[0].end}` : "06:00-14:00",
        shift_b: shifts[1] ? `${shifts[1].start}-${shifts[1].end}` : "14:00-22:00",
        shift_c: shifts[2] ? `${shifts[2].start}-${shifts[2].end}` : "22:00-06:00",
      });
    });
  }, [form]);

  const admin = true;

  return (
    <form className="space-y-4" onSubmit={form.handleSubmit(async (values) => {
      setError(""); setMessage("");
      const toShift = (name: string, text: string) => {
        const [start, end] = text.split("-");
        return { name, start, end };
      };
      try {
        await api.put("/api/settings", {
          ...values,
          shifts: values.shifts_configured ? [toShift("Shift A", values.shift_a), toShift("Shift B", values.shift_b), toShift("Shift C", values.shift_c)] : [],
        });
        document.documentElement.classList.toggle("dark", values.theme === "dark");
        localStorage.setItem("stp-theme", values.theme);
        setMotion(values.animation_enabled);
        setMessage("Settings saved.");
      } catch (reason) { setError(errorText(reason)); }
    })}>
      <h1 className="text-2xl font-bold">Settings</h1>
      <section className="card grid gap-3 p-4 md:grid-cols-2">
        <h2 className="md:col-span-2 font-semibold">General</h2>
        {[["plant_name", "Plant name"], ["plant_location", "Location"], ["plant_code", "Identification"], ["timezone", "Timezone"], ["date_format", "Date format"]].map(([name, label]) => (
          <label key={name} className="text-sm">{label}<input className="field mt-1" disabled={!admin} {...form.register(name as keyof FormValues)} /></label>
        ))}
      </section>
      <section className="card grid gap-3 p-4 md:grid-cols-3">
        <h2 className="md:col-span-3 font-semibold">Monitoring</h2>
        {[["refresh_seconds", "Refresh seconds"], ["stale_seconds", "Stale timeout"], ["retention_days", "Retention days"], ["expected_sample_seconds", "Expected sample seconds"], ["nominal_voltage_ln", "Nominal LN volts"], ["nominal_voltage_ll", "Nominal LL volts"]].map(([name, label]) => (
          <label key={name} className="text-sm">{label}<input className="field mt-1" type="number" step="any" disabled={!admin} {...form.register(name as keyof FormValues)} /></label>
        ))}
      </section>
      <section className="card grid gap-3 p-4 md:grid-cols-3">
        <h2 className="md:col-span-3 font-semibold">Machine learning and reports</h2>
        <label className="text-sm">Model<select className="field mt-1" disabled={!admin} {...form.register("ml_model")}><option value="linear">LinearRegression</option><option value="random_forest">Random forest</option><option value="gradient_boosting">Gradient boosting</option></select></label>
        <label className="text-sm">Horizon<select className="field mt-1" disabled={!admin} {...form.register("forecast_horizon")}><option value="1h">1 hour</option><option value="6h">6 hours</option><option value="24h">24 hours</option><option value="7d">7 days</option></select></label>
        <label className="text-sm">Report period<select className="field mt-1" disabled={!admin} {...form.register("report_period")}><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
        <label className="text-sm">CSV delimiter<select className="field mt-1" disabled={!admin} {...form.register("csv_delimiter")}><option value=",">Comma</option><option value=";">Semicolon</option><option value={"\t"}>Tab</option></select></label>
        <label className="text-sm">Theme<select className="field mt-1" disabled={!admin} {...form.register("theme")}><option value="light">Light</option><option value="dark">Dark</option></select></label>
        <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" disabled={!admin} {...form.register("animation_enabled")} />Animations</label>
      </section>
      <section className="card grid gap-3 p-4 md:grid-cols-3">
        <h2 className="md:col-span-3 font-semibold">Shifts</h2>
        <p className="md:col-span-3 text-sm text-slate-500">Shift windows are off until you enable them. The suggested times are only a template.</p>
        <label className="md:col-span-3 flex items-center gap-2 text-sm"><input type="checkbox" disabled={!admin} {...form.register("shifts_configured")} />Use shift analysis</label>
        <label className="text-sm">Shift A<input className="field mt-1" disabled={!admin} {...form.register("shift_a")} /></label>
        <label className="text-sm">Shift B<input className="field mt-1" disabled={!admin} {...form.register("shift_b")} /></label>
        <label className="text-sm">Shift C<input className="field mt-1" disabled={!admin} {...form.register("shift_c")} /></label>
      </section>
      {message && <p className="text-sm text-ok">{message}</p>}
      {error && <p className="text-sm text-crit">{error}</p>}
      {admin && <button className="btn-primary" type="submit">Save settings</button>}
    </form>
  );
}
