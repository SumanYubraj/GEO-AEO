import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useBrand } from "../lib/brand";
import { apiGet, apiPost } from "../lib/api";
import { AuditRun, CrawledPage, Scorecard, AuditReport, RunStatus as RunStatusApi } from "../lib/types";
import AuditOverview from "../components/AuditOverview";
import FixKit from "../components/FixKit";
import ActionPlanTab from "../components/ActionPlanTab";
import AuditHistoryTab from "../components/AuditHistoryTab";
import PageHeader from "../components/ui/PageHeader";
import TabBar from "../components/ui/TabBar";
import ProgressBar from "../components/ui/ProgressBar";
import {
  Globe, RefreshCw, CheckCircle, XCircle, AlertCircle,
  ChevronDown, ChevronUp, FileText, Zap, Clock,
  Shield, Link, AlignLeft, Hash,
} from "lucide-react";

// ── helpers ────────────────────────────────────────────────────────────────

function Signal({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium
      ${ok ? "bg-green-50 text-green-700" : "bg-red-50 text-red-600"}`}>
      {ok
        ? <CheckCircle size={10} />
        : <XCircle size={10} />}
      {label}
    </span>
  );
}

function PageTypeBadge({ type }: { type: string }) {
  const colours: Record<string, string> = {
    homepage: "bg-brand/10 text-brand",
    service:  "bg-purple-50 text-purple-700",
    about:    "bg-amber-50 text-amber-700",
    blog:     "bg-sky-50 text-sky-700",
    pricing:  "bg-emerald-50 text-emerald-700",
    contact:  "bg-pink-50 text-pink-700",
    general:  "bg-gray-100 text-gray-600",
  };
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full font-medium capitalize ${colours[type] ?? colours.general}`}>
      {type}
    </span>
  );
}

const citColor = (band: string) =>
  band === "strong" ? "text-green-600 bg-green-50"
  : band === "fair" ? "text-amber-600 bg-amber-50"
  : band === "weak" ? "text-orange-600 bg-orange-50"
  : "text-red-600 bg-red-50";

function CitabilityBadge({ score, band }: { score: number; band: string }) {
  return (
    <span
      title={`AI citability: ${band}`}
      className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-bold tnum ${citColor(band)}`}
    >
      {score}<span className="font-normal opacity-70">/100</span>
    </span>
  );
}

// ── Page row (expandable) ──────────────────────────────────────────────────

function PageRow({ page }: { page: CrawledPage }) {
  const [open, setOpen] = useState(false);
  const failed = !!page.error || page.statusCode === 0;

  return (
    <div className={`border rounded-card mb-2 overflow-hidden transition-all
      ${failed ? "border-red-200 bg-red-50/30" : "border-gray-100 bg-surface"}`}>

      {/* collapsed row */}
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-gray-50 transition-colors"
      >
        {/* page type */}
        <PageTypeBadge type={page.pageType} />

        {/* title / url */}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-ink truncate">
            {page.title || page.url}
          </p>
          <p className="text-xs text-ink-muted truncate">{page.finalUrl}</p>
        </div>

        {/* quick stats */}
        <div className="hidden sm:flex items-center gap-3 text-xs text-ink-muted shrink-0">
          {!failed && <CitabilityBadge score={page.citability.score} band={page.citability.band} />}
          <span className="flex items-center gap-1">
            <AlignLeft size={11} />
            {page.wordCount}w
          </span>
          <span className="flex items-center gap-1">
            <Clock size={11} />
            {page.loadTimeMs}ms
          </span>
          {page.statusCode > 0 && (
            <span className={`font-mono font-medium ${page.statusCode === 200 ? "text-green-600" : "text-red-500"}`}>
              {page.statusCode}
            </span>
          )}
          {failed && <span className="text-red-500 text-xs">{page.error}</span>}
        </div>

        {open ? <ChevronUp size={14} className="text-ink-muted shrink-0" /> : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
      </button>

      {/* expanded detail */}
      {open && !failed && (
        <div className="px-4 pb-4 border-t border-gray-100">
          {/* citability breakdown */}
          <div className="mt-3 mb-3 rounded-lg bg-gray-50 px-3 py-2.5">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-semibold text-ink">AI Citability</span>
              <CitabilityBadge score={page.citability.score} band={page.citability.band} />
              <span className="text-[11px] text-ink-muted capitalize">{page.citability.band}</span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {page.citability.components.map(c => (
                <span
                  key={c.key}
                  title={`${c.points}/${c.max} pts`}
                  className={`text-[10px] px-1.5 py-0.5 rounded font-medium
                    ${c.ok ? "bg-green-100 text-green-700"
                      : c.points > 0 ? "bg-amber-100 text-amber-700"
                      : "bg-red-50 text-red-500"}`}
                >
                  {c.label} {c.points}/{c.max}
                </span>
              ))}
            </div>
          </div>

          {/* signals */}
          <div className="flex flex-wrap gap-2 mt-3 mb-3">
            <Signal ok={page.isHttps}       label="HTTPS" />
            <Signal ok={page.hasAuthor}     label="Author" />
            <Signal ok={page.hasDate}       label="Date" />
            <Signal ok={page.hasStatistics} label="Statistics" />
            <Signal ok={page.hasExtLinks}   label="Ext links" />
            <Signal ok={page.hasSchemaOrg}  label="Schema.org" />
            <Signal ok={!!page.canonicalUrl} label="Canonical" />
            <Signal ok={page.h1Count === 1}  label="H1" />
          </div>

          {/* schema types */}
          {page.schemaTypes.length > 0 && (
            <div className="flex flex-wrap gap-1 mb-3">
              {page.schemaTypes.map(t => (
                <span key={t} className="text-xs bg-brand/5 text-brand px-2 py-0.5 rounded font-mono">
                  {t}
                </span>
              ))}
            </div>
          )}

          {/* meta description */}
          {page.metaDesc && (
            <p className="text-xs text-ink-muted mb-2 leading-relaxed">
              <span className="font-medium text-ink">Meta: </span>{page.metaDesc}
            </p>
          )}

          {/* raw text preview */}
          {page.rawText && (
            <details className="mt-1">
              <summary className="text-xs text-brand cursor-pointer hover:underline">
                Preview extracted text
              </summary>
              <p className="mt-2 text-xs text-ink-muted leading-relaxed bg-gray-50 rounded p-3 max-h-32 overflow-y-auto">
                {page.rawText.slice(0, 400)}…
              </p>
            </details>
          )}

          {/* stats row */}
          <div className="flex flex-wrap gap-4 mt-3 pt-3 border-t border-gray-100 text-xs text-ink-muted">
            <span className="flex items-center gap-1"><Hash size={11} /> H1: {page.h1Count} · H2: {page.h2Count}</span>
            <span className="flex items-center gap-1"><AlignLeft size={11} /> {page.wordCount} words</span>
            <span className="flex items-center gap-1"><Clock size={11} /> {page.loadTimeMs}ms</span>
            {page.canonicalUrl && (
              <span className="flex items-center gap-1 truncate max-w-xs">
                <Link size={11} /> {page.canonicalUrl}
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Summary stats bar ──────────────────────────────────────────────────────

function SummaryBar({ pages }: { pages: CrawledPage[] }) {
  const ok         = pages.filter(p => !p.error && p.statusCode === 200);
  const withSchema = ok.filter(p => p.hasSchemaOrg).length;
  const withAuthor = ok.filter(p => p.hasAuthor).length;
  const withStats  = ok.filter(p => p.hasStatistics).length;
  const httpsAll   = ok.every(p => p.isHttps);
  const avgLoad    = ok.length
    ? Math.round(ok.reduce((s, p) => s + p.loadTimeMs, 0) / ok.length)
    : 0;

  const stats = [
    { icon: FileText,  label: "Pages crawled",  value: pages.length },
    { icon: CheckCircle, label: "Successful",   value: ok.length,       colour: "text-green-600" },
    { icon: Shield,    label: "Schema.org",     value: `${withSchema}/${ok.length}` },
    { icon: Zap,       label: "Has statistics", value: `${withStats}/${ok.length}` },
    { icon: Globe,     label: "Author present", value: `${withAuthor}/${ok.length}` },
    { icon: Clock,     label: "Avg load",       value: `${avgLoad}ms` },
    { icon: Link,      label: "All HTTPS",      value: httpsAll ? "Yes" : "No",
      colour: httpsAll ? "text-green-600" : "text-red-500" },
  ];

  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 mb-6">
      {stats.map(({ icon: Icon, label, value, colour }) => (
        <div key={label} className="bg-surface rounded-card border border-gray-100 shadow-card p-3 text-center">
          <Icon size={16} className={`mx-auto mb-1 ${colour ?? "text-brand"}`} />
          <p className={`text-base font-bold tnum ${colour ?? "text-ink"}`}>{value}</p>
          <p className="text-[10px] text-ink-muted leading-tight mt-0.5">{label}</p>
        </div>
      ))}
    </div>
  );
}

// ── Main page ──────────────────────────────────────────────────────────────

// PRD § Module B's 4 tabs. "Fix Kit" (duplicate-content detection + generated
// code artifacts) predates this PRD and isn't one of its tabs -- its content
// now lives as a supplementary section at the bottom of Details rather than
// being dropped, since it's still useful, just not part of the spec'd nav.
const TABS = (pageCount: number) => [
  { key: "overview", label: "Overview" },
  { key: "action-plan", label: "Action Plan" },
  { key: "details", label: `Details (${pageCount})` },
  { key: "history", label: "History" },
];

export default function GeoAuditPage() {
  const { brand } = useBrand();
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get("tab") ?? "overview";
  const setTab = (key: string) => setSearchParams((prev) => {
    const next = new URLSearchParams(prev);
    next.set("tab", key);
    return next;
  }, { replace: true });

  const [run, setRun]         = useState<AuditRun | null>(null);
  const [pages, setPages]     = useState<CrawledPage[]>([]);
  const [starting, setStarting] = useState(false);
  const [error, setError]     = useState("");
  const [filter, setFilter]   = useState<string>("all");
  const [scorecard, setScorecard] = useState<Scorecard | null>(null);
  const [report, setReport]   = useState<AuditReport | null>(null);
  // Second phase of the same "Re-run Audit" click -- see AuditRun.analysisRunId.
  // Starlette runs background tasks in queued order, so this genuinely doesn't
  // start executing until the crawl + authority refresh above it finish; until
  // then it just polls at 0% rather than being hidden, so a long crawl doesn't
  // read as "nothing happening."
  const [analysisRunState, setAnalysisRunState] = useState<RunStatusApi | null>(null);
  const pollRef               = useRef<ReturnType<typeof setInterval> | null>(null);

  // Load latest run on mount
  useEffect(() => {
    if (!brand) return;
    apiGet<AuditRun | null>(`/geo-audit/latest?brandId=${brand.id}`)
      .then(r => { if (r) { setRun(r); if (r.status === "completed") loadResults(r.runId); } })
      .catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand?.id]);

  // Poll while either phase is running
  useEffect(() => {
    const auditDone = !run || run.status === "completed" || run.status === "failed";
    const analysisDone = !run?.analysisRunId
      || (analysisRunState && (analysisRunState.status === "completed" || analysisRunState.status === "failed"));
    if (!run || (auditDone && analysisDone)) return;

    pollRef.current = setInterval(async () => {
      try {
        const s = await apiGet<RunStatusApi>(`/runs/${run.runId}/status`);
        setRun(prev => prev ? {
          ...prev,
          status: s.status,
          completedSteps: s.completed,
          totalSteps: s.total,
        } : prev);
        if (s.status === "completed") loadResults(run.runId);
      } catch {/* no-op */}

      if (run.analysisRunId) {
        try {
          const a = await apiGet<RunStatusApi>(`/runs/${run.analysisRunId}/status`);
          setAnalysisRunState(a);
          if (a.status === "completed") {
            // Re-fetch: /geo-audit/{runId}/score always reads whichever
            // AnalysisRun most recently completed, so the scorecard's AI
            // Citation dimension only reflects this fresh run once this fires.
            loadResults(run.runId);
          }
        } catch {/* no-op */}
      }
    }, 2000);
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.runId, run?.status, run?.analysisRunId, analysisRunState?.status]);

  async function loadResults(runId: string) {
    try {
      const [p, s, r] = await Promise.all([
        apiGet<CrawledPage[]>(`/geo-audit/${runId}/pages`),
        apiGet<Scorecard>(`/geo-audit/${runId}/score`),
        apiGet<AuditReport>(`/geo-audit/${runId}/report`),
      ]);
      setPages(p);
      setScorecard(s);
      setReport(r);
    } catch {/* no-op */}
  }

  async function triggerRun() {
    if (!brand) return;
    setError("");
    setStarting(true);
    setPages([]);
    setScorecard(null);
    setReport(null);
    setAnalysisRunState(null);
    setTab("overview");
    try {
      const r = await apiPost<AuditRun>("/geo-audit/run", { brandId: brand.id });
      setRun(r);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Could not start audit.");
    } finally {
      setStarting(false);
    }
  }

  const crawlPercent = run
    ? Math.min(100, Math.round((run.completedSteps / Math.max(run.totalSteps, 1)) * 100))
    : 0;

  const auditRunning = !!run && run.status !== "completed" && run.status !== "failed";
  // Undefined until the first poll response arrives -- treated as "still
  // queued, hasn't started" rather than "done", since the analysis background
  // task genuinely doesn't run until the crawl + authority tasks ahead of it
  // finish (see trigger_audit_crawl's docstring on background-task ordering).
  const analysisRunning = !!run?.analysisRunId
    && analysisRunState?.status !== "completed" && analysisRunState?.status !== "failed";
  // The combined action isn't over until BOTH phases are -- this drives the
  // header button and the top progress panel, so "Re-run Audit" only becomes
  // clickable again once AI Citation has genuinely finished refreshing too.
  const isRunning = auditRunning || analysisRunning;
  const isDone    = run?.status === "completed";

  const pageTypes  = ["all", ...Array.from(new Set(pages.map(p => p.pageType)))];
  const filtered   = filter === "all" ? pages : pages.filter(p => p.pageType === filter);

  if (!brand) {
    return (
      <div className="flex items-center justify-center py-20">
        <p className="text-sm text-ink-muted">No brand found. Complete setup first.</p>
      </div>
    );
  }

  return (
    <div>
      <PageHeader icon={Globe} title="GEO Audit" subtitle={brand.domain}>
        <button
          onClick={triggerRun}
          disabled={!!isRunning || starting}
          className="flex items-center gap-2 px-4 py-2 rounded-md bg-brand text-white text-sm font-semibold
            hover:bg-brand-dark disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          <RefreshCw size={14} className={isRunning ? "animate-spin" : ""} />
          {auditRunning ? "Crawling…"
            : analysisRunning ? "Querying AI engines…"
            : starting ? "Starting…"
            : isDone ? "Re-run Audit" : "Run Audit"}
        </button>
      </PageHeader>

      {error && (
        <div className="mb-4 flex items-center gap-2 bg-red-50 border border-red-200 rounded-card px-4 py-3 text-sm text-red-700">
          <AlertCircle size={15} />
          {error}
        </div>
      )}

      {!run && !starting && (
        <div className="text-center py-20">
          <div className="mx-auto mb-5 h-16 w-16 rounded-2xl bg-brand/10 flex items-center justify-center">
            <Globe size={28} className="text-brand" />
          </div>
          <h2 className="text-lg font-semibold text-ink mb-2">Run your first GEO Audit</h2>
          <p className="text-sm text-ink-muted mb-6 max-w-sm mx-auto">
            We'll crawl <strong>{brand.domain}</strong>, extract signals from every page, and — if you
            have tracked prompts — ask ChatGPT, Gemini and Perplexity about you too, all from this one button.
          </p>
          <button
            onClick={triggerRun}
            className="px-6 py-3 rounded-lg bg-brand text-white font-semibold text-sm
              hover:bg-brand-dark transition-colors shadow-lg shadow-brand/20"
          >
            Start audit →
          </button>
        </div>
      )}

      {isRunning && run && (
        <div className="bg-surface rounded-card border border-gray-100 shadow-card p-6 mb-6 space-y-5">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                {auditRunning
                  ? <RefreshCw size={14} className="text-brand animate-spin shrink-0" />
                  : <CheckCircle size={14} className="text-green-600 shrink-0" />}
                <div>
                  <p className="text-sm font-semibold text-ink">Crawling {brand.domain}</p>
                  <p className="text-xs text-ink-muted mt-0.5">
                    {auditRunning ? "Fetching pages, extracting signals, checking domain authority…" : "Done."}
                  </p>
                </div>
              </div>
              <span className="text-xl font-bold text-brand tnum">{crawlPercent}%</span>
            </div>
            <ProgressBar percent={crawlPercent} />
            <p className="mt-2 text-xs text-ink-muted tnum">{run.completedSteps} / {run.totalSteps} pages</p>
          </div>

          {run.analysisRunId && (
            <div className="pt-4 border-t border-gray-100">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  {analysisRunning
                    ? <RefreshCw size={14} className="text-brand animate-spin shrink-0" />
                    : <CheckCircle size={14} className="text-green-600 shrink-0" />}
                  <div>
                    <p className="text-sm font-semibold text-ink">Querying AI engines</p>
                    <p className="text-xs text-ink-muted mt-0.5">
                      {auditRunning
                        ? "Starts once the crawl above finishes."
                        : analysisRunning
                          ? "Asking ChatGPT, Gemini and Perplexity your tracked prompts — this is what refreshes AI Citation."
                          : "Done."}
                    </p>
                  </div>
                </div>
                <span className="text-xl font-bold text-brand tnum">{analysisRunState?.percent ?? 0}%</span>
              </div>
              <ProgressBar percent={analysisRunState?.percent ?? 0} />
              {analysisRunState && (
                <p className="mt-2 text-xs text-ink-muted tnum">
                  {analysisRunState.completed} / {analysisRunState.total} executions
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {isDone && pages.length > 0 && (
        <>
          <TabBar tabs={TABS(pages.length)} active={tab} onChange={setTab} />

          {tab === "overview" && (
            scorecard
              ? <AuditOverview card={scorecard} onViewActionPlan={() => setTab("action-plan")} />
              : <div className="text-center py-12 text-sm text-ink-muted">Scoring…</div>
          )}

          {tab === "action-plan" && run && (
            <ActionPlanTab runId={run.runId} />
          )}

          {tab === "details" && (
            <>
              <SummaryBar pages={pages} />
              <div className="flex items-center gap-2 mb-4 flex-wrap">
                {pageTypes.map(t => (
                  <button
                    key={t}
                    onClick={() => setFilter(t)}
                    className={`px-3 py-1.5 rounded-md text-xs font-medium capitalize transition-colors
                      ${filter === t
                        ? "bg-brand text-white"
                        : "bg-surface border border-gray-200 text-ink-muted hover:text-ink"}`}
                  >
                    {t === "all" ? `All (${pages.length})` : `${t} (${pages.filter(p => p.pageType === t).length})`}
                  </button>
                ))}
              </div>
              <div className="mb-6">
                {filtered.map(page => (
                  <PageRow key={page.id} page={page} />
                ))}
              </div>

              {/* Supplementary: duplicate-content detection + generated fix
                  artifacts. Not a PRD tab, kept here rather than dropped. */}
              {report && <FixKit report={report} />}
            </>
          )}

          {tab === "history" && brand && (
            <AuditHistoryTab brandId={brand.id} />
          )}
        </>
      )}

      {isDone && pages.length === 0 && (
        <div className="text-center py-12 text-sm text-ink-muted">
          Loading crawl results…
        </div>
      )}
    </div>
  );
}
