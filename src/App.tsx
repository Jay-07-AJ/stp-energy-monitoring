import { Navigate, Route, Routes } from "react-router-dom";
import { PlantProvider } from "./context/PlantContext";
import { Shell } from "./components/layout/Shell";
import { OverviewPage } from "./pages/Overview";
import { LivePage } from "./pages/Live";
import { AnalysisPage } from "./pages/Analysis";
import { EnergyPage } from "./pages/Energy";
import { ForecastPage } from "./pages/Forecast";
import { AnomaliesPage } from "./pages/Anomalies";
import { HistoryPage } from "./pages/History";
import { ReportsPage } from "./pages/Reports";
import { ExportPage } from "./pages/ExportPage";
import { HostingPage } from "./pages/Hosting";
import { ArchitecturePage } from "./pages/Architecture";
import { SettingsPage } from "./pages/Settings";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/overview" replace />} />
      <Route element={<PlantProvider><Shell /></PlantProvider>}>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<OverviewPage />} />
        <Route path="/live" element={<LivePage />} />
        <Route path="/analysis" element={<AnalysisPage />} />
        <Route path="/energy" element={<EnergyPage />} />
        <Route path="/forecast" element={<ForecastPage />} />
        <Route path="/anomalies" element={<AnomaliesPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/export" element={<ExportPage />} />
        <Route path="/hosting" element={<HostingPage />} />
        <Route path="/architecture" element={<ArchitecturePage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/overview" replace />} />
    </Routes>
  );
}
