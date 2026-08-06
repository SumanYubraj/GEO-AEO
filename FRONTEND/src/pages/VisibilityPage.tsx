import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useBrand } from "../lib/brand";
import { apiGet } from "../lib/api";
import { RunStatus } from "../lib/types";
import CompetitorsTab from "../components/CompetitorsTab";
import CitationTab from "../components/CitationTab";
import PromptTab from "../components/PromptTab";
import BrandAuthorityTab from "../components/BrandAuthorityTab";
import PageHeader from "../components/ui/PageHeader";
import TabBar from "../components/ui/TabBar";
import ProgressBar from "../components/ui/ProgressBar";
import { Sparkles, AlertCircle, Globe } from "lucide-react";

// PRD § Filter Bar offers Last 7 / 30 / 90 days; "All time" is kept because a
// brand with a single run would otherwise see an empty dashboard.
const PERIODS = [
  { label: "7 days", value: 7 },
  { label: "30 days", value: 30 },
  { label: "90 days", value: 90 },
  { label: "All time", value: 0 },
];

const TABS = [
  { key: "competitors", label: "Competitors" },
  { key: "citation", label: "Citation" },
  { key: "authority", label: "Brand Authority" },
  { key: "prompt", label: "Prompt" },
];

// This page is read-only for triggering runs -- AI Visibility now only starts
// from GEO Audit's "Re-run Audit" button (which bundles it with the site
// crawl + authority refresh, see BACKEND's trigger_audit_crawl), or from the
// setup wizard's first run. This page still polls and shows progress if one
// is in flight, so navigating here mid-run isn't a dead end.
export default function VisibilityPage() {
  const { brand } = useBrand();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get("tab") ?? "competitors";

  const [run, setRun] = useState<RunStatus | null>(null);
  const [period, setPeriod] = useState(30);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const setTab = (key: string) => setSearchParams((prev) => {
    const next = new URLSearchParams(prev);
    next.set("tab", key);
    return next;
  }, { replace: true });

  useEffect(() => {
    if (!brand) return;
    apiGet<RunStatus | null>(`/analysis/latest?brandId=${brand.id}`).then(r => { if (r) setRun(r); }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand?.id]);

  useEffect(() => {
    if (!run || run.status === "completed" || run.status === "failed") return;
    pollRef.current = setInterval(async () => {
      try {
        const s = await apiGet<RunStatus>(`/runs/${run.runId}/status`);
        setRun(s);
      } catch {/* no-op */}
    }, 2000);
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.runId, run?.status]);

  const isRunning = run && run.status !== "completed" && run.status !== "failed";
  const hasEverRun = !!run;

  if (!brand) {
    return (
      <div className="flex items-center justify-center py-20">
        <p className="text-sm text-ink-muted">No brand found. Complete setup first.</p>
      </div>
    );
  }

  return (
    <div>
      <PageHeader icon={Sparkles} title="AI Visibility" subtitle={brand.name}>
        {hasEverRun && (
          <select
            value={period}
            onChange={(e) => setPeriod(Number(e.target.value))}
            className="text-xs border border-gray-200 rounded-md px-2 py-1.5 text-ink-muted focus:outline-none"
          >
            {PERIODS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
          </select>
        )}
      </PageHeader>

      {/* A run that dies in the background used to leave every tab showing a
          bland "no data yet" empty state, with the reason visible only in the
          server log. Surface it instead. */}
      {run?.status === "failed" && (
        <div className="mb-4 flex items-start gap-2 bg-red-50 border border-red-200 rounded-card px-4 py-3 text-sm text-red-700">
          <AlertCircle size={15} className="mt-0.5 shrink-0" />
          <span>
            <strong>The last analysis failed.</strong>{" "}
            {run.error ?? "No reason was recorded — check the backend log."} Re-run it from GEO Audit.
          </span>
        </div>
      )}

      {!hasEverRun && (
        <div className="text-center py-20">
          <div className="mx-auto mb-5 h-16 w-16 rounded-2xl bg-brand/10 flex items-center justify-center">
            <Sparkles size={28} className="text-brand" />
          </div>
          <h2 className="text-lg font-semibold text-ink mb-2">No AI Visibility data yet</h2>
          <p className="text-sm text-ink-muted mb-6 max-w-sm mx-auto">
            AI Visibility now runs together with your GEO Audit — one click asks ChatGPT, Gemini and
            Perplexity your tracked prompts and sees whether <strong>{brand.name}</strong> gets
            mentioned, alongside a fresh site crawl.
          </p>
          <button
            onClick={() => navigate("/dashboard/geo-audit")}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-brand text-white font-semibold
              text-sm hover:bg-brand-dark transition-colors shadow-lg shadow-brand/20"
          >
            <Globe size={16} /> Go to GEO Audit →
          </button>
        </div>
      )}

      {isRunning && run && (
        <div className="bg-surface rounded-card border border-gray-100 shadow-card p-6 mb-6">
          <div className="flex items-center justify-between mb-3">
            <div>
              <p className="text-sm font-semibold text-ink">Querying AI engines…</p>
              <p className="text-xs text-ink-muted mt-0.5">
                Started from GEO Audit — please keep a tab open until it finishes.
              </p>
            </div>
            <span className="text-2xl font-bold text-brand tnum">{run.percent}%</span>
          </div>
          <ProgressBar percent={run.percent} />
          <p className="mt-2 text-xs text-ink-muted tnum">{run.completed} / {run.total} executions</p>
        </div>
      )}

      {hasEverRun && !isRunning && (
        <>
          <TabBar tabs={TABS} active={tab} onChange={setTab} />
          {tab === "competitors" && <CompetitorsTab brandId={brand.id} period={period} />}
          {tab === "citation" && (
            <CitationTab
              brandId={brand.id}
              period={period}
              periods={PERIODS}
              onPeriodChange={setPeriod}
            />
          )}
          {tab === "authority" && <BrandAuthorityTab brandId={brand.id} />}
          {tab === "prompt" && <PromptTab brandId={brand.id} period={period} />}
        </>
      )}
    </div>
  );
}
