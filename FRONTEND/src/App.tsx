import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "./lib/auth";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import SetupBrand from "./pages/SetupBrand";
import SetupCompetitors from "./pages/SetupCompetitors";
import SetupTopics from "./pages/SetupTopics";
import SetupFirstRun from "./pages/SetupFirstRun";
import GeoAuditPage from "./pages/GeoAuditPage";
import VisibilityPage from "./pages/VisibilityPage";
import BrandSettingsPage from "./pages/BrandSettingsPage";
import AppShell from "./components/shell/AppShell";

function RequireAuth({ children }: { children: JSX.Element }) {
  const { me, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="flex h-screen items-center justify-center text-ink-muted text-sm">Loading…</div>;
  if (!me) return <Navigate to="/login" state={{ from: location }} replace />;
  return children;
}

function RequireGuest({ children }: { children: JSX.Element }) {
  const { me, loading } = useAuth();
  if (loading) return null;
  if (me) return <Navigate to="/dashboard/geo-audit" replace />;
  // guest: stay on page
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<RequireGuest><LoginPage /></RequireGuest>} />
      <Route path="/setup/brand" element={<RequireAuth><SetupBrand /></RequireAuth>} />
      <Route path="/setup/competitors" element={<RequireAuth><SetupCompetitors /></RequireAuth>} />
      <Route path="/setup/topics" element={<RequireAuth><SetupTopics /></RequireAuth>} />
      <Route path="/setup/first-run" element={<RequireAuth><SetupFirstRun /></RequireAuth>} />

      <Route element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route path="/dashboard/geo-audit" element={<GeoAuditPage />} />
        <Route path="/dashboard/visibility" element={<VisibilityPage />} />
        <Route path="/settings/brand" element={<BrandSettingsPage />} />
      </Route>

      <Route path="/" element={<LandingPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
