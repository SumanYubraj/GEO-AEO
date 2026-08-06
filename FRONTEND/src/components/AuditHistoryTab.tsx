import { useEffect, useState } from "react";
import { apiGet, ApiError } from "../lib/api";
import { AuditHistory, HistoryRow } from "../lib/types";
import { AlertCircle, ArrowDown, ArrowUp, ChevronDown, ChevronRight, Info, Minus } from "lucide-react";

function DeltaBadge({ delta }: { delta: number | null }) {
  if (delta === null) return <span className="text-xs text-ink-muted">—</span>;
  if (delta === 0) {
    return <span className="inline-flex items-center gap-0.5 text-xs text-ink-muted tnum"><Minus size={11} /> 0</span>;
  }
  const up = delta > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 text-xs font-medium tnum ${up ? "text-green-600" : "text-red-600"}`}>
      <Icon size={11} />{Math.abs(delta)}
    </span>
  );
}

function HistoryRowItem({ row }: { row: HistoryRow }) {
  const [open, setOpen] = useState(false);
  const date = new Date(row.triggeredAt);

  return (
    <li className="border-t border-gray-50 first:border-t-0">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 py-3 text-left transition-colors hover:bg-gray-50/60"
      >
        {open ? <ChevronDown size={13} className="shrink-0 text-ink-muted" /> : <ChevronRight size={13} className="shrink-0 text-ink-muted" />}
        <span className="w-24 shrink-0 text-xs text-ink-muted tnum">
          {date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}
        </span>
        <span className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100">
          <span className="block h-full rounded-full" style={{ width: `${row.overallScore}%`, backgroundColor: row.gradeColor }} />
        </span>
        <span className="w-10 shrink-0 text-right text-sm font-bold tnum text-ink">{row.overallScore}</span>
        <span
          className="w-7 shrink-0 rounded px-1 py-0.5 text-center text-xs font-bold text-white"
          style={{ backgroundColor: row.gradeColor }}
        >
          {row.grade}
        </span>
        <span className="w-12 shrink-0 text-right"><DeltaBadge delta={row.delta} /></span>
        {row.isLatest && (
          <span className="shrink-0 rounded-full bg-brand/10 px-2 py-0.5 text-[10px] font-semibold text-brand">Latest</span>
        )}
      </button>
      {open && (
        <div className="grid grid-cols-2 gap-3 pb-4 pl-9 sm:grid-cols-3">
          {row.dimensions.map((d) => (
            <div key={d.key} className="rounded-md border border-gray-100 bg-canvas px-2.5 py-2">
              <p className="mb-1 truncate text-[11px] text-ink-muted">{d.label}</p>
              {d.status === "pending" ? (
                <p className="text-xs text-ink-muted">Pending</p>
              ) : (
                <div className="h-1.5 overflow-hidden rounded-full bg-gray-200">
                  <div
                    className={`h-full rounded-full ${
                      d.severity === "good" ? "bg-green-500" : d.severity === "fair" ? "bg-amber-500" : "bg-red-500"
                    }`}
                    style={{ width: `${d.score ?? 0}%` }}
                  />
                </div>
              )}
              <p className="mt-1 text-right text-xs font-semibold tnum text-ink">{d.score ?? "—"}</p>
            </div>
          ))}
        </div>
      )}
    </li>
  );
}

export default function AuditHistoryTab({ brandId }: { brandId: string }) {
  const [history, setHistory] = useState<AuditHistory | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setHistory(null);
    setError("");
    apiGet<AuditHistory>(`/geo-audit/history?brandId=${brandId}`)
      .then(setHistory)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load audit history."));
  }, [brandId]);

  if (error) {
    return (
      <div role="alert" className="flex items-center gap-2 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        <AlertCircle size={15} /> {error}
      </div>
    );
  }
  if (!history) {
    return <div className="h-64 animate-pulse rounded-card border border-gray-100 bg-surface shadow-card" />;
  }

  const latest = history.rows.find((r) => r.isLatest);

  return (
    <div className="space-y-4">
      <section className="rounded-card border border-gray-100 bg-surface p-5 shadow-card">
        <div className="mb-1 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-ink">Score over time</h3>
          {latest && (
            <span className="text-2xl font-bold tnum" style={{ color: latest.gradeColor }}>
              {latest.overallScore}/100
            </span>
          )}
        </div>
        {history.rows.length < 2 && (
          <p className="flex items-center gap-1.5 text-xs text-ink-muted">
            <Info size={12} /> Delta appears from your second run onward.
          </p>
        )}
      </section>

      <section className="rounded-card border border-gray-100 bg-surface p-5 shadow-card">
        {history.rows.length === 0 ? (
          <p className="py-8 text-center text-sm text-ink-muted">No completed audits yet.</p>
        ) : (
          <ul>
            {history.rows.map((r) => <HistoryRowItem key={r.runId} row={r} />)}
          </ul>
        )}
      </section>
    </div>
  );
}
