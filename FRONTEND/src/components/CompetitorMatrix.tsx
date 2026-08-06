import { useState } from "react";
import { CompetitorsOverview, VisibilityMetric } from "../lib/types";
import { heatMapColor } from "../lib/colors";
import HeatMapCell from "./HeatMapCell";
import { Info, Plus, Trash2 } from "lucide-react";

const METRIC_LABEL: Record<VisibilityMetric, string> = {
  visibility: "Visibility Score",
  share_of_voice: "Share of Voice",
};

const METRIC_HELP: Record<VisibilityMetric, string> = {
  visibility: "Answers naming this brand ÷ all answers on that platform.",
  share_of_voice: "This brand's mentions ÷ all tracked brands' mentions on that platform.",
};

const LEGEND_STOPS = [0, 25, 50, 75, 100];

export default function CompetitorMatrix({
  data, metric, onMetricChange, onAddCompetitor, onDeleteCompetitor,
}: {
  data: CompetitorsOverview;
  metric: VisibilityMetric;
  onMetricChange: (metric: VisibilityMetric) => void;
  onAddCompetitor: () => void;
  onDeleteCompetitor: (brandName: string) => void;
}) {
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const { platforms, rows, totalExecutions } = data;

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card">
      <header className="flex flex-wrap items-start justify-between gap-3 p-5 pb-4 border-b border-gray-100">
        <div>
          <h3 className="text-sm font-semibold text-ink">Competitor matrix</h3>
          <p className="text-xs text-ink-muted mt-0.5">
            Every tracked brand against every AI platform ·{" "}
            <span className="tnum">{totalExecutions}</span> answers analysed
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="matrixMetric" className="sr-only">Metric</label>
          <select
            id="matrixMetric"
            value={metric}
            onChange={(e) => onMetricChange(e.target.value as VisibilityMetric)}
            className="text-xs border border-gray-200 rounded-md px-2 py-1.5 text-ink bg-surface
              focus:outline-none focus:ring-2 focus:ring-brand"
          >
            <option value="visibility">{METRIC_LABEL.visibility}</option>
            <option value="share_of_voice">{METRIC_LABEL.share_of_voice}</option>
          </select>
          <button
            onClick={onAddCompetitor}
            className="flex items-center gap-1.5 rounded-md border border-brand px-2.5 py-1.5 text-xs
              font-medium text-brand hover:bg-brand hover:text-white transition-colors"
          >
            <Plus size={13} /> Add competitor
          </button>
        </div>
      </header>

      {totalExecutions === 0 ? (
        <p className="p-8 text-center text-sm text-ink-muted">
          No AI Visibility data yet — run an analysis to populate the matrix.
        </p>
      ) : (
        <>
          {/* Wide tables scroll inside their own container so the page body never does. */}
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <caption className="sr-only">
                {METRIC_LABEL[metric]} per brand and AI platform. {METRIC_HELP[metric]}
              </caption>
              <thead>
                <tr className="text-[11px] uppercase tracking-wide text-ink-muted">
                  <th scope="col" className="text-left font-medium px-5 py-2 w-52">Brand</th>
                  <th scope="col" className="text-center font-medium px-1.5 py-2 w-20">All</th>
                  {platforms.map((p) => (
                    <th key={p.key} scope="col" className="text-center font-medium px-1.5 py-2">
                      <span title={p.note}>{p.label}</span>
                      {!p.available && <span className="ml-1 text-ink-muted/70" aria-hidden>*</span>}
                    </th>
                  ))}
                  <th scope="col" className="w-10" aria-label="Row actions" />
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const overall = heatMapColor(row.overall);
                  return (
                    <tr
                      key={row.brand}
                      className={row.isOwner ? "bg-brand/[0.03]" : "hover:bg-gray-50/60 transition-colors"}
                    >
                      <th scope="row" className="text-left font-normal px-5 py-1">
                        <div
                          className={`flex items-center gap-2 min-w-0 ${
                            // 3px left accent on your own row, per the PRD.
                            row.isOwner ? "border-l-[3px] border-brand -ml-5 pl-[17px]" : ""
                          }`}
                        >
                          <span className={`truncate ${row.isOwner ? "font-semibold text-ink" : "text-ink"}`}>
                            {row.brand}
                          </span>
                          {row.isOwner && (
                            <span className="shrink-0 text-[10px] font-semibold text-brand bg-brand/10 rounded px-1.5 py-0.5">
                              You
                            </span>
                          )}
                        </div>
                        {row.domain && (
                          <span className={`block text-[11px] text-ink-muted truncate ${row.isOwner ? "pl-[14px]" : ""}`}>
                            {row.domain}
                          </span>
                        )}
                      </th>

                      <td className="px-1.5 py-1">
                        <div
                          className="h-9 rounded-md flex items-center justify-center text-xs font-bold tnum border border-gray-100"
                          style={{ backgroundColor: overall.background, color: overall.text }}
                          title={`${row.overall}% overall · ${row.mentions} mentions`}
                        >
                          {row.overall}%
                        </div>
                      </td>

                      {platforms.map((p) => {
                        const cell = row.cells[p.key];
                        return (
                          <td key={p.key} className="px-1.5 py-1">
                            <HeatMapCell
                              value={cell?.value ?? 0}
                              mentions={cell?.mentions}
                              executions={cell?.executions}
                              unavailable={!p.available || !cell}
                            />
                          </td>
                        );
                      })}

                      <td className="px-2 py-1 text-right">
                        {!row.isOwner && (
                          pendingDelete === row.brand ? (
                            <div className="flex items-center justify-end gap-1">
                              <button
                                onClick={() => { onDeleteCompetitor(row.brand); setPendingDelete(null); }}
                                className="text-[11px] font-semibold text-red-600 hover:underline"
                              >
                                Remove
                              </button>
                              <button
                                onClick={() => setPendingDelete(null)}
                                className="text-[11px] text-ink-muted hover:underline"
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <button
                              onClick={() => setPendingDelete(row.brand)}
                              aria-label={`Stop tracking ${row.brand}`}
                              className="text-ink-muted/50 hover:text-red-600 transition-colors"
                            >
                              <Trash2 size={14} />
                            </button>
                          )
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <footer className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 border-t border-gray-100">
            <p className="flex items-center gap-1.5 text-[11px] text-ink-muted">
              <Info size={12} className="shrink-0" />
              {METRIC_HELP[metric]}
              {platforms.some((p) => !p.available) && (
                <span className="ml-1">* not queried — no public API.</span>
              )}
            </p>
            <div className="flex items-center gap-1.5" aria-hidden>
              <span className="text-[11px] text-ink-muted">0%</span>
              {LEGEND_STOPS.map((stop) => (
                <span
                  key={stop}
                  className="h-3 w-6 rounded-sm border border-gray-200"
                  style={{ backgroundColor: heatMapColor(stop).background }}
                />
              ))}
              <span className="text-[11px] text-ink-muted">100%</span>
            </div>
          </footer>
        </>
      )}
    </section>
  );
}
