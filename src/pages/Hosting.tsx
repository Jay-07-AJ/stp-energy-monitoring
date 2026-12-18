import { useEffect, useState } from "react";
import { api, errorText } from "../services/api";
import { Badge } from "../components/common/Status";

type Hosting = {
  public_url: string;
  ftp_host: string;
  ftp_username: string;
  db_host: string;
  db_port: number;
  db_name: string;
  db_user: string;
  sslmode: string;
  password_configured: boolean;
  last_test_ok: boolean | null;
  last_test_message: string | null;
  hosted_database_connected: boolean;
  active_database: { driver?: string; host?: string | null; database?: string | null; username?: string | null };
  note: string;
};

export function HostingPage() {
  const [config, setConfig] = useState<Hosting | null>(null);
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() { api.get("/api/hosting").then((response) => setConfig(response.data)); }
  useEffect(load, []);

  async function submit(path: "test" | "database") {
    if (!config) return;
    setError(""); setMessage("");
    try {
      const response = await api.post(`/api/hosting/${path}`, {
        db_host: config.db_host, db_port: config.db_port, db_name: config.db_name, db_user: config.db_user, db_password: password, sslmode: config.sslmode,
      });
      setMessage(response.data.message || "Saved. The password is not shown again.");
      setPassword("");
      if (path === "database") setConfig(response.data);
      else load();
    } catch (reason) { setError(errorText(reason)); }
  }

  if (!config) return null;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Hosting and database</h1>
      <p className="max-w-3xl text-sm text-slate-500">{config.note}</p>
      <div className="grid gap-3 md:grid-cols-2">
        <article className="card p-4 text-sm"><div className="text-slate-500">Public site</div><div className="font-semibold">{config.public_url}</div></article>
        <article className="card p-4 text-sm"><div className="text-slate-500">FTP</div><div>{config.ftp_host} · {config.ftp_username}</div><p className="mt-1 text-xs text-slate-500">The FTP password is not stored in this application.</p></article>
        <article className="card p-4 text-sm"><div className="text-slate-500">Active database</div><div>{config.active_database.driver} {config.active_database.host || "local file"} / {config.active_database.database}</div><Badge value={config.hosted_database_connected ? "up" : "not_configured"} /></article>
        <article className="card p-4 text-sm"><div className="text-slate-500">Last connection test</div><div>{config.last_test_message || "Not tested"}</div></article>
      </div>
      <form className="card grid gap-3 p-4 md:grid-cols-2" onSubmit={(event) => event.preventDefault()}>
        <label className="text-sm">Host<input className="field mt-1" value={config.db_host} onChange={(event) => setConfig({ ...config, db_host: event.target.value })} /></label>
        <label className="text-sm">Port<input className="field mt-1" type="number" value={config.db_port} onChange={(event) => setConfig({ ...config, db_port: Number(event.target.value) })} /></label>
        <label className="text-sm">Database<input className="field mt-1" value={config.db_name} onChange={(event) => setConfig({ ...config, db_name: event.target.value })} /></label>
        <label className="text-sm">Login<input className="field mt-1" value={config.db_user} onChange={(event) => setConfig({ ...config, db_user: event.target.value })} /></label>
        <label className="text-sm">SSL<input className="field mt-1" value={config.sslmode} onChange={(event) => setConfig({ ...config, sslmode: event.target.value })} /></label>
        <label className="text-sm">Password<input className="field mt-1" type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Write-only" /></label>
        <div className="flex gap-2 md:col-span-2"><button className="btn-ghost" type="button" onClick={() => submit("test")}>Test connection</button><button className="btn-primary" type="button" onClick={() => submit("database")}>Save and connect</button></div>
      </form>
      {message && <p className="text-sm text-ok">{message}</p>}
      {error && <p className="text-sm text-crit">{error}</p>}
    </div>
  );
}
