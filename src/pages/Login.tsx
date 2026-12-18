import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { Waves } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { errorText } from "../services/api";
import { useState } from "react";

const schema = z.object({
  username: z.string().min(1, "Username is required"),
  password: z.string().min(1, "Password is required"),
});

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [message, setMessage] = useState("");
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema), defaultValues: { username: "", password: "" } });

  return (
    <div className="grid min-h-screen place-items-center bg-canvas px-4 dark:bg-ink">
      <form className="card w-full max-w-md p-8" onSubmit={form.handleSubmit(async (values) => {
        try {
          await login(values.username, values.password);
          navigate("/overview");
        } catch (error) { setMessage(errorText(error)); }
      })}>
        <div className="mb-6 flex items-center gap-3">
          <div className="grid h-12 w-12 place-items-center rounded-2xl bg-navy text-cyan"><Waves /></div>
          <div>
            <h1 className="text-xl font-bold">STP Energy Monitoring</h1>
            <p className="text-sm text-slate-500">Electrical parameter analysis</p>
          </div>
        </div>
        <label className="label">Username</label>
        <input className="field mb-3" {...form.register("username")} />
        <label className="label">Password</label>
        <input className="field" type="password" {...form.register("password")} />
        {message && <p className="mt-3 text-sm text-crit">{message}</p>}
        <button className="btn-primary mt-5 w-full" type="submit">Sign in</button>
        <p className="mt-4 text-xs text-slate-500">Authorized plant users only. Meter readings appear after the ESP32 receiver posts telemetry.</p>
      </form>
    </div>
  );
}
