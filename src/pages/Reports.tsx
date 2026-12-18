import { useRef, useState } from "react";
import html2canvas from "html2canvas";
import jsPDF from "jspdf";
import { api, errorText } from "../services/api";
import { formatValue } from "../config/parameters";

export function ReportsPage() {
  const [period, setPeriod] = useState("daily");
  const [report, setReport] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const sheet = useRef<HTMLDivElement>(null);

  async function generate() {
    setBusy(true); setError("");
    try { setReport((await api.post("/api/reports/generate", { period })).data); }
    catch (reason) { setError(errorText(reason)); }
    finally { setBusy(false); }
  }

  async function download() {
    if (!sheet.current) return;
    const canvas = await html2canvas(sheet.current, { scale: 2, backgroundColor: "#ffffff" });
    const pdf = new jsPDF("p", "mm", "a4");
    const pageWidth = 210;
    const pageHeight = 297;
    const imageWidth = pageWidth;
    const imageHeight = (canvas.height * imageWidth) / canvas.width;
    let heightLeft = imageHeight;
    let position = 0;
    const image = canvas.toDataURL("image/png");
    pdf.addImage(image, "PNG", 0, position, imageWidth, imageHeight);
    heightLeft -= pageHeight;
    while (heightLeft > 0) {
      position = heightLeft - imageHeight;
      pdf.addPage();
      pdf.addImage(image, "PNG", 0, position, imageWidth, imageHeight);
      heightLeft -= pageHeight;
    }
    pdf.save(`stp-${period}-report.pdf`);
  }

  const stats = (section?: { stats?: Record<string, { min: number | null; max: number | null; avg: number | null }> }) => Object.entries(section?.stats || {});

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-2xl font-bold">Reports</h1>
        {["daily", "weekly", "monthly"].map((item) => <button key={item} className={period === item ? "btn-primary" : "btn-ghost"} onClick={() => setPeriod(item)}>{item}</button>)}
        <button className="btn-primary" disabled={busy} onClick={generate}>{busy ? "Generating" : "Generate"}</button>
        <button className="btn-ghost" disabled={!report} onClick={download}>Download PDF</button>
        <button className="btn-ghost" disabled={!report} onClick={() => window.print()}>Print</button>
      </div>
      {error && <p className="text-sm text-crit">{error}</p>}
      {report && (
        <div ref={sheet} className="mx-auto max-w-[800px] space-y-4 bg-white p-8 text-navy">
          <p className="text-xs uppercase tracking-[0.2em] text-teal">STP Energy Monitoring System</p>
          <h2 className="text-3xl font-bold">{report.plant?.name}</h2>
          <p>{report.plant?.location} · {report.plant?.code}</p>
          <p className="text-sm">Period {report.start} to {report.end}. Generated {report.generated_at}. Samples {report.sample_count}.</p>
          <h3 className="text-xl font-bold">Executive summary</h3>
          <p>Active energy consumption in this period is {formatValue(report.energy?.registers?.total_kwh?.consumption, 3)} kWh. Peak demand is {formatValue(report.energy?.demand?.peak_kw, 3)} kW.</p>
          {[["Voltage", report.voltage], ["Current", report.current], ["Power", report.power], ["Power factor", report.power_factor], ["Power quality", report.quality]].map(([title, section]) => (
            <section key={String(title)}>
              <h3 className="text-lg font-bold">{String(title)}</h3>
              <table className="w-full text-sm"><tbody>{stats(section as any).map(([key, value]) => <tr key={key}><td>{key}</td><td>min {formatValue(value.min, 3)}</td><td>avg {formatValue(value.avg, 3)}</td><td>max {formatValue(value.max, 3)}</td></tr>)}</tbody></table>
            </section>
          ))}
          <h3 className="text-lg font-bold">Alerts</h3>
          <p>Critical {report.alerts?.critical} · Warning {report.alerts?.warning} · Total {report.alerts?.total}</p>
          <h3 className="text-lg font-bold">Recommendations</h3>
          <ul className="list-disc pl-5 text-sm">{(report.recommendations || []).map((item: string) => <li key={item}>{item}</li>)}</ul>
          <h3 className="text-lg font-bold">Conclusion</h3>
          <p className="text-sm">{report.conclusion}</p>
        </div>
      )}
    </div>
  );
}
