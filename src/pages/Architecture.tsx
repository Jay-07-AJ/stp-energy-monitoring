import { motion } from "framer-motion";
import { usePlant } from "../context/PlantContext";
import { LayerRow as Row } from "../components/common/Status";

const flow = ["Selec MFM384-C", "RS-485 Modbus RTU", "RS-485 to TTL", "ESP32-S3 transmitter", "RA-02 LoRa 433 MHz", "ESP32-S3 receiver", "Wi-Fi HTTP", "FastAPI", "PostgreSQL", "React SCADA"];

export function ArchitecturePage() {
  const { overview } = usePlant();
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Project information and architecture</h1>
      <p className="max-w-3xl text-sm text-slate-500">IoT-based electrical parameter monitoring, energy analytics and predictive intelligence for a sewage treatment plant. The receiver remains the source of meter measurements. Cloud connectivity is not required for LoRa reception.</p>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="mb-3 font-semibold">Data path</h2>
          <div className="space-y-2">
            {flow.map((step, index) => (
              <motion.div key={step} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: index * 0.05 }} className="flex items-center gap-3">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-teal/15 text-xs font-bold text-teal">{index + 1}</span>
                <div className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-white/10">{step}</div>
                {index < flow.length - 1 && <span className="text-cyan">↓</span>}
              </motion.div>
            ))}
          </div>
        </section>
        <section className="card p-5">
          <h2 className="mb-2 font-semibold">Communication status</h2>
          {(overview?.system.layers || []).map((layer) => <Row key={layer.name} {...layer} />)}
        </section>
      </div>
      <section className="grid gap-3 md:grid-cols-3">
        <article className="card p-4 text-sm"><h3 className="font-semibold">Objective</h3><p className="mt-2 text-slate-600 dark:text-slate-300">Monitor 25 electrical parameters from the Selec MFM384-C, retain history, and support engineering analysis without presenting missing values as zero.</p></article>
        <article className="card p-4 text-sm"><h3 className="font-semibold">Software</h3><p className="mt-2 text-slate-600 dark:text-slate-300">React, TypeScript, FastAPI, PostgreSQL, scikit-learn. Forecasts use a chronological split. ThingSpeak is not part of this system.</p></article>
        <article className="card p-4 text-sm"><h3 className="font-semibold">Hosting</h3><p className="mt-2 text-slate-600 dark:text-slate-300">Dashboard target: stpenergymonitoring.hitachi.stvincentngp.edu.in. Database host: pg8001.site4now.net:6432. FTP host: win5212.site4now.net.</p></article>
      </section>
    </div>
  );
}
