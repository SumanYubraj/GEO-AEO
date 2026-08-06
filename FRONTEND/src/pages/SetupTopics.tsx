import { useNavigate, useLocation } from "react-router-dom";
import SetupShell from "../components/SetupShell";
import TopicsEditor from "../components/TopicsEditor";

export default function SetupTopics() {
  const navigate = useNavigate();
  const location = useLocation();
  const brandId: string = (location.state as { brandId: string } | null)?.brandId ?? "";

  if (!brandId) {
    return (
      <SetupShell step={3} title="Topics" subtitle="">
        <p className="text-sm text-red-600">Brand not found — please restart setup.</p>
        <button onClick={() => navigate("/setup/brand")} className="mt-4 text-xs text-brand underline">← Start over</button>
      </SetupShell>
    );
  }

  return (
    <SetupShell step={3} title="Topics & prompts" subtitle="Define what questions AI engines should answer about your brand.">
      <TopicsEditor
        brandId={brandId}
        onBack={() => navigate("/setup/competitors", { state: { brandId } })}
        onSaved={() => navigate("/setup/first-run", { state: { brandId } })}
      />
    </SetupShell>
  );
}
