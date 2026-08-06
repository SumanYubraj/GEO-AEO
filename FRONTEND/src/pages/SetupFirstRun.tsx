import { useEffect, useRef, useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { apiPost, apiGet } from "../lib/api";
import { FirstRunResult, RunStatus } from "../lib/types";
import SetupShell from "../components/SetupShell";
import { ApiError } from "../lib/api";
import { CheckCircle, Loader2 } from "lucide-react";

type Phase = "confirm" | "running" | "done";

function ProgressBar({ percent }: { percent: number }) {
  return (
    <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
      <div
        className="h-full bg-brand rounded-full transition-all duration-500"
        style={{ width: `${percent}%` }}
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      />
    </div>
  );
}

function RunCard({ label, status }: { label: string; status: RunStatus | null }) {
  const pct = status?.percent ?? 0;
  const done = status?.status === "completed";
  return (
    <div className="rounded-card border border-gray-200 bg-surface p-4">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-medium text-ink">{label}</span>
        {done ? (
          <CheckCircle size={16} className="text-green-600" />
        ) : (
          <Loader2 size={16} className="text-brand animate-spin" />
        )}
      </div>
      <ProgressBar percent={pct} />
      <p className="mt-1 text-xs text-ink-muted tnum">{pct}% complete</p>
    </div>
  );
}

export default function SetupFirstRun() {
  const navigate = useNavigate();
  const location = useLocation();
  const brandId: string = (location.state as { brandId: string } | null)?.brandId ?? "";

  const [runAnalysis, setRunAnalysis] = useState(true);
  const [runAudit, setRunAudit] = useState(true);
  const [phase, setPhase] = useState<Phase>("confirm");
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);

  const [analysisStatus, setAnalysisStatus] = useState<RunStatus | null>(null);
  const [auditStatus, setAuditStatus] = useState<RunStatus | null>(null);
  const runIds = useRef<{ analysis?: string; audit?: string }>({});
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const bothDone =
    (!runAnalysis || analysisStatus?.status === "completed") &&
    (!runAudit || auditStatus?.status === "completed");

  const startRuns = async () => {
    if (!runAnalysis && !runAudit) { setError("Select at least one run to start."); return; }
    setError("");
    setStarting(true);
    try {
      const result = await apiPost<FirstRunResult>("/setup/first-run", {
        brandId,
        runAnalysis,
        runAudit,
      });
      if (result.analysis) runIds.current.analysis = result.analysis.runId;
      if (result.audit) runIds.current.audit = result.audit.runId;
      setPhase("running");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start runs.");
    } finally {
      setStarting(false);
    }
  };

  // Poll status every 2 s
  useEffect(() => {
    if (phase !== "running") return;

    const poll = async () => {
      const { analysis, audit } = runIds.current;
      if (analysis && (!analysisStatus || analysisStatus.status !== "completed")) {
        try {
          const s = await apiGet<RunStatus>(`/runs/${analysis}/status`);
          setAnalysisStatus(s);
        } catch {/* no-op */}
      }
      if (audit && (!auditStatus || auditStatus.status !== "completed")) {
        try {
          const s = await apiGet<RunStatus>(`/runs/${audit}/status`);
          setAuditStatus(s);
        } catch {/* no-op */}
      }
    };

    poll();
    pollRef.current = setInterval(poll, 2000);
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  // Stop polling when done
  useEffect(() => {
    if (bothDone && phase === "running") {
      if (pollRef.current) clearInterval(pollRef.current);
      setPhase("done");
    }
  }, [bothDone, phase]);

  if (!brandId) {
    return (
      <SetupShell step={4} title="First run" subtitle="">
        <p className="text-sm text-red-600">Brand not found — please restart setup.</p>
        <button onClick={() => navigate("/setup/brand")} className="mt-4 text-xs text-brand underline">← Start over</button>
      </SetupShell>
    );
  }

  return (
    <SetupShell step={4} title="Run your first analysis" subtitle="We'll scan AI engines and audit your site. This takes 30–60 seconds.">

      {phase === "confirm" && (
        <>
          {error && (
            <p role="alert" className="mb-4 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">{error}</p>
          )}

          <div className="space-y-3 mb-6">
            <ToggleCard
              checked={runAnalysis}
              onChange={setRunAnalysis}
              title="AI Visibility Analysis"
              description="Query ChatGPT, Gemini, Perplexity & Google AI Overviews — find where your brand is mentioned."
            />
            <ToggleCard
              checked={runAudit}
              onChange={setRunAudit}
              title="GEO Audit"
              description="Crawl your website, score AI-readiness across 6 dimensions, and surface content gaps."
            />
          </div>

          <div className="flex gap-3">
            <button
              onClick={() => navigate("/setup/topics", { state: { brandId } })}
              className="flex-1 rounded-md border border-gray-300 text-ink py-2.5 text-sm font-medium hover:bg-gray-50 transition-colors"
            >
              ← Back
            </button>
            <button
              onClick={startRuns}
              disabled={starting}
              className="flex-1 rounded-md bg-brand text-white py-2.5 text-sm font-semibold hover:bg-brand-dark disabled:opacity-50 transition-colors"
            >
              {starting ? "Starting…" : "Start now →"}
            </button>
          </div>
        </>
      )}

      {phase === "running" && (
        <div className="space-y-4">
          <p className="text-xs text-ink-muted mb-2">Runs are in progress — please keep this tab open.</p>
          {runAnalysis && <RunCard label="AI Visibility Analysis" status={analysisStatus} />}
          {runAudit && <RunCard label="GEO Audit" status={auditStatus} />}
        </div>
      )}

      {phase === "done" && (
        <div className="text-center py-6">
          <CheckCircle size={48} className="text-green-500 mx-auto mb-4" />
          <h3 className="text-base font-semibold text-ink mb-1">Setup complete!</h3>
          <p className="text-sm text-ink-muted mb-6">Your first results are ready. Head to the dashboard to explore.</p>
          <div className="flex flex-col gap-2 items-center">
            {runAnalysis && (
              <button
                onClick={() => navigate("/dashboard/visibility")}
                className="rounded-md bg-brand text-white px-6 py-2.5 text-sm font-semibold hover:bg-brand-dark transition-colors w-full max-w-xs"
              >
                View AI Visibility →
              </button>
            )}
            {runAudit && (
              <button
                onClick={() => navigate("/dashboard/geo-audit")}
                className={`rounded-md px-6 py-2.5 text-sm font-semibold transition-colors w-full max-w-xs ${
                  runAnalysis
                    ? "border border-gray-300 text-ink hover:bg-gray-50"
                    : "bg-brand text-white hover:bg-brand-dark"
                }`}
              >
                View GEO Audit →
              </button>
            )}
          </div>
        </div>
      )}
    </SetupShell>
  );
}

function ToggleCard({
  checked, onChange, title, description,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  title: string;
  description: string;
}) {
  return (
    <label className={`flex items-start gap-3 rounded-card border p-4 cursor-pointer transition-colors ${checked ? "border-brand bg-brand/5" : "border-gray-200 bg-surface"}`}>
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-4 w-4 rounded border-gray-300 text-brand focus:ring-brand"
      />
      <div>
        <p className="text-sm font-medium text-ink">{title}</p>
        <p className="text-xs text-ink-muted mt-0.5">{description}</p>
      </div>
    </label>
  );
}
