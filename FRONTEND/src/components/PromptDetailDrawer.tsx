import { useEffect, useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { apiGet } from "../lib/api";
import { ExecutionStatus, PromptDetail, PromptExecutionDetail } from "../lib/types";
import { platformLabel } from "../lib/citationStyles";
import Favicon from "./ui/Favicon";
import { Minus, TrendingDown, TrendingUp, X } from "lucide-react";

const HISTORY_PREVIEW = 10;   // PRD: "Show latest 10 rows by default"

const STATUS_STYLE: Record<ExecutionStatus, { label: string; className: string }> = {
  mentioned: { label: "Mentioned", className: "bg-green-50 text-green-700" },
  brand_and_competitors: { label: "Brand + competitors", className: "bg-brand/10 text-brand" },
  competitors_only: { label: "Competitors only", className: "bg-amber-50 text-amber-700" },
  not_mentioned: { label: "Not mentioned", className: "bg-red-50 text-red-700" },
  error: { label: "Failed", className: "bg-gray-100 text-ink-muted" },
};

const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function MetricCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-md border border-gray-100 bg-canvas px-3 py-2.5">
      <p className="text-[10px] uppercase tracking-wide text-ink-muted">{label}</p>
      <p className="text-lg font-bold text-ink tnum">{value}</p>
      {sub && <p className="truncate text-[11px] text-ink-muted">{sub}</p>}
    </div>
  );
}

function HistoryRow({ row }: { row: PromptExecutionDetail }) {
  const [open, setOpen] = useState(false);
  const style = STATUS_STYLE[row.status] ?? STATUS_STYLE.error;

  return (
    <>
      <tr className="border-t border-gray-50">
        <td className="py-1.5 pr-2 text-[11px] text-ink-muted tnum">
          {new Date(row.executedAt).toISOString().slice(0, 10)}
        </td>
        <td className="py-1.5 pr-2">
          <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${style.className}`}>
            {style.label}
          </span>
        </td>
        <td className="py-1.5 pr-2">
          {row.competitors.length === 0 ? (
            <span className="text-[11px] text-ink-muted">—</span>
          ) : (
            <span className="text-[11px] text-ink-muted" title={row.competitors.join(", ")}>
              {row.competitors.length === 1 ? row.competitors[0] : `${row.competitors.length} rivals`}
            </span>
          )}
        </td>
        <td className="py-1.5 pr-1 text-right text-[11px] text-ink-muted">
          {platformLabel(row.platform)}
        </td>
        <td className="py-1.5 text-right">
          <button onClick={() => setOpen((v) => !v)} className="text-[11px] text-brand hover:underline">
            {open ? "Hide" : "View"}
          </button>
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={5} className="pb-2">
            {row.citedUrls.length > 0 && (
              <div className="mb-1.5 flex flex-wrap gap-1">
                {row.citedUrls.map((c, i) => (
                  <a key={i} href={c.url} target="_blank" rel="noreferrer"
                     className="flex max-w-[160px] items-center gap-1 rounded bg-brand/5 px-1.5 py-0.5 text-[10px] text-brand hover:underline">
                    <Favicon domain={c.domain} size={10} />
                    <span className="truncate">{c.domain}</span>
                  </a>
                ))}
              </div>
            )}
            <p className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded bg-gray-50 p-2 text-[11px] leading-relaxed text-ink-muted">
              {row.rawResponse || "No response text recorded."}
            </p>
          </td>
        </tr>
      )}
    </>
  );
}

export default function PromptDetailDrawer({ promptId, onClose }: { promptId: string; onClose: () => void }) {
  const [detail, setDetail] = useState<PromptDetail | null>(null);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    setDetail(null);
    setShowAll(false);
    apiGet<PromptDetail>(`/prompts/${promptId}/detail`).catch(() => null).then(setDetail);
  }, [promptId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const TrendIcon = detail?.trend === "up" ? TrendingUp : detail?.trend === "down" ? TrendingDown : Minus;
  const history = detail
    ? (showAll ? detail.history : detail.history.slice(0, HISTORY_PREVIEW))
    : [];

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div className="absolute inset-0 bg-ink/20" onClick={onClose} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label="Prompt detail"
        className="relative flex h-full w-[420px] max-w-full flex-col bg-surface shadow-2xl"
      >
        <header className="flex items-start justify-between gap-3 border-b border-gray-100 px-5 py-4">
          <div className="min-w-0">
            {detail ? (
              <>
                <p className="text-sm font-semibold leading-snug text-ink">{detail.text}</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-gray-100 px-1.5 py-0.5 text-[10px] font-medium text-ink-muted">
                    {detail.topicName}
                  </span>
                  <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium capitalize ${
                    detail.status === "active" ? "bg-green-50 text-green-700" : "bg-gray-100 text-ink-muted"
                  }`}>
                    {detail.status}
                  </span>
                  {detail.branded && (
                    <span title="Excluded from the AI Citation score."
                          className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                      Branded
                    </span>
                  )}
                </div>
              </>
            ) : (
              <p className="text-sm font-semibold text-ink">Prompt detail</p>
            )}
          </div>
          <button onClick={onClose} aria-label="Close panel" className="shrink-0 text-ink-muted transition-colors hover:text-ink">
            <X size={18} />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {!detail ? (
            <p className="text-sm text-ink-muted">Loading…</p>
          ) : detail.executions === 0 ? (
            <p className="text-sm text-ink-muted">No AI Visibility runs for this prompt yet.</p>
          ) : (
            <div className="space-y-5">
              <div className="grid grid-cols-3 gap-2">
                <MetricCard
                  label="Visibility"
                  value={`${detail.visibility}%`}
                  sub={detail.trend}
                />
                <MetricCard
                  label="Executions"
                  value={String(detail.executions)}
                  sub={`${detail.mentions} had mentions`}
                />
                <MetricCard
                  label="Mention rate"
                  value={`${detail.mentionRate}%`}
                  sub={detail.topEngine ? `Top: ${platformLabel(detail.topEngine)}` : undefined}
                />
              </div>

              <div className="flex items-center gap-1.5 text-[11px] text-ink-muted">
                <TrendIcon size={12} className={
                  detail.trend === "up" ? "text-green-600" : detail.trend === "down" ? "text-red-500" : ""
                } />
                Trend over this prompt's history: {detail.trend}
              </div>

              <section>
                <h4 className="mb-2 text-xs font-semibold text-ink">Daily visibility · last 14 days</h4>
                {detail.dailyVisibility.length < 2 ? (
                  <p className="py-6 text-center text-[11px] text-ink-muted">
                    Needs runs on at least two days to draw a line.
                  </p>
                ) : (
                  <div style={{ width: "100%", height: 140 }}>
                    <ResponsiveContainer>
                      <LineChart data={detail.dailyVisibility} margin={{ left: -22, right: 8, top: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                        <XAxis dataKey="date" tickFormatter={shortDate} tick={{ fontSize: 10, fill: "#64748B" }} />
                        <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: "#64748B" }} />
                        <Tooltip
                          labelFormatter={(d: string) => new Date(d).toLocaleDateString()}
                          formatter={(v: number) => [`${v}%`, "Visibility"]}
                          contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 11 }}
                        />
                        <Line dataKey="value" type="monotone" stroke="#1A56DB" strokeWidth={2} dot={{ r: 2 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </section>

              <section>
                <h4 className="mb-2 text-xs font-semibold text-ink">Mention rate by engine</h4>
                <div style={{ width: "100%", height: 140 }}>
                  <ResponsiveContainer>
                    <BarChart data={detail.mentionRateByEngine} margin={{ left: -22, right: 8, top: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                      <XAxis dataKey="platform" tickFormatter={platformLabel} tick={{ fontSize: 10, fill: "#64748B" }} />
                      <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: "#64748B" }} />
                      <Tooltip
                        labelFormatter={platformLabel}
                        formatter={(v: number) => [`${v}%`, "Mention rate"]}
                        contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 11 }}
                      />
                      <Bar dataKey="mentionRate" fill="#1A56DB" barSize={26} radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section>
                <h4 className="mb-2 text-xs font-semibold text-ink">Execution history</h4>
                <table className="w-full">
                  <thead>
                    <tr className="text-[10px] uppercase tracking-wide text-ink-muted">
                      <th scope="col" className="pb-1 text-left font-medium">Date</th>
                      <th scope="col" className="pb-1 text-left font-medium">Status</th>
                      <th scope="col" className="pb-1 text-left font-medium">Competitors</th>
                      <th scope="col" className="pb-1 text-right font-medium">Engine</th>
                      <th scope="col" className="pb-1" />
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((row, i) => <HistoryRow key={`${row.executedAt}-${row.platform}-${i}`} row={row} />)}
                  </tbody>
                </table>
                {detail.history.length > HISTORY_PREVIEW && (
                  <button
                    onClick={() => setShowAll((v) => !v)}
                    className="mt-2 text-[11px] text-brand hover:underline"
                  >
                    {showAll ? "Show latest 10" : `Show all ${detail.history.length}`}
                  </button>
                )}
              </section>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
