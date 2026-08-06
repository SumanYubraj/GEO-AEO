import { AlertTriangle, CheckCircle2, Lock, Radio } from "lucide-react";
import { Scorecard, ScoreDimension, ScoreFinding } from "../lib/types";
import GeoScoreGauge from "./ui/GeoScoreGauge";
import PlatformReadinessList from "./PlatformReadinessList";

// PRD § Score Breakdown severity bands -- distinct from the generic
// score-threshold barColor() in lib/colors.ts (80/60 split): these use the
// scorecard's own severity field (70/40 split) so the bar always agrees with
// the severity badge next to it.
const SEVERITY_BAR: Record<string, string> = {
  good: "bg-green-500", fair: "bg-amber-500", critical: "bg-red-500",
};
const SEVERITY_TEXT: Record<string, string> = {
  good: "text-green-600", fair: "text-amber-600", critical: "text-red-500",
};
const SEVERITY_BADGE: Record<string, string> = {
  good: "bg-green-50 text-green-700", fair: "bg-amber-50 text-amber-700", critical: "bg-red-50 text-red-700",
};

function DimensionRow({ d }: { d: ScoreDimension }) {
  if (d.status === "pending") {
    return (
      <div className="flex items-center gap-3 py-2.5">
        <span className="w-9 shrink-0 text-right text-[11px] text-ink-muted tnum">{d.weight}%</span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Lock size={12} className="shrink-0 text-ink-muted" />
            <span className="text-sm text-ink-muted">{d.label}</span>
            <span className="rounded bg-gray-100 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-ink-muted">Pending</span>
          </div>
          <p className="mt-0.5 text-xs text-ink-muted/80">{d.pendingReason}</p>
        </div>
        <span className="w-9 shrink-0 text-right text-sm text-ink-muted">—</span>
      </div>
    );
  }
  const score = d.score ?? 0;
  const severity = d.severity ?? "fair";
  return (
    <div className="flex items-center gap-3 py-2.5">
      <span className="w-9 shrink-0 text-right text-[11px] text-ink-muted tnum">{d.weight}%</span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-ink">{d.label}</span>
          <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide ${SEVERITY_BADGE[severity]}`}>
            {severity}
          </span>
        </div>
        <div className="mt-1 h-2 overflow-hidden rounded-full bg-gray-100">
          <div className={`h-full rounded-full ${SEVERITY_BAR[severity]}`} style={{ width: `${score}%` }} />
        </div>
        <p className="mt-1 text-xs text-ink-muted">{d.summary}</p>
      </div>
      <span className={`w-9 shrink-0 text-right text-sm font-bold tnum ${SEVERITY_TEXT[severity]}`}>{score}</span>
    </div>
  );
}

function FindingCard({ f }: { f: ScoreFinding }) {
  const style: Record<string, string> = {
    high: "border-red-200 bg-red-50", medium: "border-amber-200 bg-amber-50", low: "border-slate-200 bg-slate-50",
  };
  const dot: Record<string, string> = { high: "bg-red-500", medium: "bg-amber-500", low: "bg-slate-400" };
  return (
    <div className={`rounded-lg border px-3 py-2.5 ${style[f.severity] ?? "border-slate-200 bg-slate-50"}`}>
      <div className="flex items-center gap-2">
        <span className={`h-2 w-2 shrink-0 rounded-full ${dot[f.severity] ?? "bg-slate-400"}`} />
        <p className="text-sm font-medium text-ink">{f.title}</p>
      </div>
      <p className="mt-1 pl-4 text-xs leading-relaxed text-ink-muted">{f.detail}</p>
    </div>
  );
}

export default function AuditOverview({ card, onViewActionPlan }: { card: Scorecard; onViewActionPlan: () => void }) {
  const gaps = card.findings.filter((f) => f.severity !== "good");
  const strengths = card.findings.filter((f) => f.severity === "good");

  const laggingDims = card.laggingDimensions
    .map((key) => card.dimensions.find((d) => d.key === key))
    .filter((d): d is ScoreDimension => !!d);
  // The PRD's "3 lowest-scoring dimensions" can include a dimension that's
  // still doing fine (e.g. 89/100) when everything else scores even higher --
  // only actually badge it as a problem if its own severity says so.
  const anyLaggingIsWeak = laggingDims.some((d) => d.severity && d.severity !== "good");

  return (
    <div className="space-y-6">
      {/* Score hero */}
      <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
        <div className="flex flex-wrap items-center gap-8">
          <GeoScoreGauge
            score={card.overall} grade={card.grade} gradeLabel={card.gradeLabel} color={card.gradeColor}
          />
          <div className="min-w-[240px] flex-1">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-ink">GEO Readiness Score</h2>
              <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-ink-muted tnum">
                {card.thingsToFix} thing{card.thingsToFix === 1 ? "" : "s"} to fix
              </span>
            </div>

            {card.nextGrade ? (
              <div className="mb-3">
                <div className="mb-1 flex items-center justify-between text-xs text-ink-muted">
                  <span>Progress to grade {card.nextGrade}</span>
                  <span className="tnum">{card.pointsToNext} pt{card.pointsToNext === 1 ? "" : "s"} to go</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-gray-100">
                  <div className="h-full rounded-full bg-brand" style={{ width: `${card.gradeProgress * 100}%` }} />
                </div>
              </div>
            ) : (
              <p className="mb-3 text-xs font-medium text-green-600">Top grade reached.</p>
            )}

            <p className="text-sm leading-relaxed text-ink-muted">{card.narrative}</p>
          </div>
        </div>
      </section>

      {/* Score breakdown */}
      <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
        <h3 className="mb-2 text-sm font-semibold text-ink">Score breakdown</h3>
        <div className="divide-y divide-gray-50">
          {card.dimensions.map((d) => <DimensionRow key={d.key} d={d} />)}
        </div>
      </section>

      {/* Platform readiness */}
      {card.platformReadiness.length > 0 && (
        <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <div className="mb-1 flex items-center gap-2">
            <Radio size={16} className="text-brand" />
            <h3 className="text-sm font-semibold text-ink">Platform readiness</h3>
          </div>
          <p className="mb-2 text-xs text-ink-muted">Whether each AI platform can actually crawl and cite this site.</p>
          <PlatformReadinessList rows={card.platformReadiness} />
        </section>
      )}

      {/* Where you're lagging */}
      {laggingDims.length > 0 && (
        <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <div className="mb-4 flex items-center gap-2">
            <AlertTriangle size={16} className={anyLaggingIsWeak ? "text-amber-500" : "text-ink-muted"} />
            <h3 className="text-sm font-semibold text-ink">Where you're lagging</h3>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            {laggingDims.map((d) => {
              const action = card.actions.find((a) => a.dimension === d.key);
              const severity = d.severity ?? "fair";
              return (
                <div key={d.key} className="rounded-lg border border-gray-100 bg-canvas p-3">
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className="text-xs font-semibold text-ink">{d.label}</span>
                    <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold tnum ${SEVERITY_BADGE[severity]}`}>
                      {d.score ?? 0}/100
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-ink-muted">
                    {action?.detail ?? d.summary}
                  </p>
                </div>
              );
            })}
          </div>
          <button
            onClick={onViewActionPlan}
            className="mt-4 text-xs font-semibold text-brand hover:underline"
          >
            See your action plan →
          </button>
        </section>
      )}

      {/* Findings */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <div className="mb-4 flex items-center gap-2">
            <AlertTriangle size={16} className="text-amber-500" />
            <h3 className="text-sm font-semibold text-ink">All issues</h3>
            <span className="text-xs text-ink-muted tnum">({gaps.length})</span>
          </div>
          {gaps.length === 0 ? (
            <p className="text-sm text-ink-muted">No issues in the measured dimensions.</p>
          ) : (
            <div className="space-y-2">{gaps.map((f, i) => <FindingCard key={i} f={f} />)}</div>
          )}
        </div>

        <div className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <div className="mb-4 flex items-center gap-2">
            <CheckCircle2 size={16} className="text-green-600" />
            <h3 className="text-sm font-semibold text-ink">Strengths</h3>
            <span className="text-xs text-ink-muted tnum">({strengths.length})</span>
          </div>
          {strengths.length === 0 ? (
            <p className="text-sm text-ink-muted">—</p>
          ) : (
            <div className="space-y-3">
              {strengths.map((f, i) => (
                <div key={i} className="flex items-start gap-2">
                  <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-green-600" />
                  <div>
                    <p className="text-sm font-medium text-ink">{f.title}</p>
                    <p className="text-xs text-ink-muted">{f.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
