import { useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { SentimentSummary, TrendGroupBy, VisibilityMetric, VisibilityTrends } from "../lib/types";
import { seriesColor, seriesDash } from "../lib/colors";
import SegmentedControl from "./ui/SegmentedControl";
import SentimentBarChart from "./SentimentBarChart";
import { ArrowDown, ArrowUp, Minus } from "lucide-react";

type SubView = "trends" | "sentiment";

const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function DeltaBadge({ delta }: { delta: number | null }) {
  if (delta === null) {
    return <span className="inline-flex items-center gap-0.5 text-[11px] text-ink-muted">—</span>;
  }
  if (Math.abs(delta) < 0.05) {
    return (
      <span className="inline-flex items-center gap-0.5 text-[11px] text-ink-muted tnum">
        <Minus size={10} /> 0
      </span>
    );
  }
  const up = delta > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 text-[11px] tnum ${up ? "text-green-600" : "text-red-600"}`}>
      <Icon size={10} />
      {Math.abs(delta).toFixed(1)}
    </span>
  );
}

export default function VisibilityTrendChart({
  trends, sentiment, groupBy, metric, onGroupByChange, onMetricChange,
}: {
  trends: VisibilityTrends;
  sentiment: SentimentSummary | null;
  groupBy: TrendGroupBy;
  metric: VisibilityMetric;
  onGroupByChange: (value: TrendGroupBy) => void;
  onMetricChange: (value: VisibilityMetric) => void;
}) {
  const [view, setView] = useState<SubView>("trends");
  // Clicking a legend row hides that line -- with six overlapping series this
  // is the difference between a readable chart and a bowl of spaghetti.
  const [hidden, setHidden] = useState<Set<string>>(new Set());

  const toggle = (key: string) =>
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key); else next.add(key);
      return next;
    });

  // Recharts wants one row per x-value with a column per series.
  const chartData = useMemo(
    () => trends.dates.map((date) => {
      const row: Record<string, string | number> = { date };
      for (const s of trends.series) {
        row[s.key] = s.points.find((p) => p.date === date)?.value ?? 0;
      }
      return row;
    }),
    [trends],
  );

  const enoughHistory = trends.dates.length >= 2;

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <header className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <h3 className="text-sm font-semibold text-ink">Visibility trends</h3>
          {view === "trends" && trends.truncated > 0 && (
            <p className="text-xs text-ink-muted mt-0.5">
              Showing your brand and the top 5 competitors by visibility.{" "}
              {trends.truncated} more {trends.truncated === 1 ? "is" : "are"} tracked but not displayed.
            </p>
          )}
        </div>
        <SegmentedControl<SubView>
          ariaLabel="Trends view"
          value={view}
          onChange={setView}
          options={[{ value: "trends", label: "Trends" }, { value: "sentiment", label: "Sentiment" }]}
        />
      </header>

      {view === "sentiment" ? (
        sentiment
          ? <SentimentBarChart data={sentiment} />
          : <p className="py-12 text-center text-sm text-ink-muted">Loading sentiment…</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2 mb-4">
            <label htmlFor="trendGroupBy" className="text-[11px] text-ink-muted">Group by</label>
            <select
              id="trendGroupBy" value={groupBy}
              onChange={(e) => { setHidden(new Set()); onGroupByChange(e.target.value as TrendGroupBy); }}
              className="text-xs border border-gray-200 rounded-md px-2 py-1.5 text-ink bg-surface
                focus:outline-none focus:ring-2 focus:ring-brand"
            >
              <option value="competitors">Competitors</option>
              <option value="platforms">Platforms</option>
            </select>

            <label htmlFor="trendMetric" className="ml-2 text-[11px] text-ink-muted">Metric</label>
            <select
              id="trendMetric" value={metric}
              onChange={(e) => onMetricChange(e.target.value as VisibilityMetric)}
              className="text-xs border border-gray-200 rounded-md px-2 py-1.5 text-ink bg-surface
                focus:outline-none focus:ring-2 focus:ring-brand"
            >
              <option value="visibility">Visibility</option>
              <option value="share_of_voice">Share of Voice</option>
            </select>
          </div>

          {!enoughHistory ? (
            <div className="py-12 text-center">
              <p className="text-sm text-ink-muted">
                Not enough history yet — run the analysis on more than one day to plot a trend.
              </p>
              <p className="mt-1 text-xs text-ink-muted">
                Current values are in the table below.
              </p>
            </div>
          ) : (
            <div style={{ width: "100%", height: 260 }}>
              <ResponsiveContainer>
                <LineChart data={chartData} margin={{ left: -12, right: 16, top: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                  <XAxis dataKey="date" tickFormatter={shortDate} tick={{ fontSize: 11, fill: "#64748B" }} />
                  <YAxis
                    domain={[0, 100]} tickFormatter={(v) => `${v}%`}
                    tick={{ fontSize: 11, fill: "#64748B" }}
                  />
                  <Tooltip
                    labelFormatter={(d: string) => new Date(d).toLocaleDateString()}
                    formatter={(value: number, name: string) => [`${value}%`, name]}
                    contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }}
                  />
                  {trends.series.map((s, i) => (
                    hidden.has(s.key) ? null : (
                      <Line
                        key={s.key}
                        dataKey={s.key}
                        name={s.label}
                        type="monotone"
                        stroke={s.isOwner ? seriesColor(0) : seriesColor(i)}
                        strokeDasharray={s.isOwner ? undefined : seriesDash(i)}
                        strokeWidth={s.isOwner ? 2.5 : 1.75}
                        dot={{ r: 2 }}
                        activeDot={{ r: 4 }}
                      />
                    )
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Sidebar table — doubles as the interactive legend and as the
              accessible text alternative to the chart. */}
          <table className="mt-4 w-full text-sm">
            <caption className="sr-only">
              Latest {metric === "visibility" ? "visibility" : "share of voice"} per{" "}
              {groupBy === "platforms" ? "platform" : "brand"}, with change vs. the previous period.
            </caption>
            <thead>
              <tr className="text-[11px] uppercase tracking-wide text-ink-muted border-b border-gray-100">
                <th scope="col" className="text-left font-medium py-1.5">
                  {groupBy === "platforms" ? "Platform" : "Brand"}
                </th>
                <th scope="col" className="text-right font-medium py-1.5 w-20">Value</th>
                <th scope="col" className="text-right font-medium py-1.5 w-24">vs. prev.</th>
              </tr>
            </thead>
            <tbody>
              {trends.series.map((s, i) => {
                const off = hidden.has(s.key);
                return (
                  <tr key={s.key} className="border-b border-gray-50 last:border-0">
                    <th scope="row" className="text-left font-normal py-1.5">
                      <button
                        onClick={() => toggle(s.key)}
                        aria-pressed={!off}
                        title={off ? `Show ${s.label}` : `Hide ${s.label}`}
                        className={`flex items-center gap-2 min-w-0 text-left transition-opacity
                          ${off ? "opacity-40" : ""}`}
                      >
                        <span
                          className="h-0.5 w-4 shrink-0 rounded"
                          style={{ backgroundColor: s.isOwner ? seriesColor(0) : seriesColor(i) }}
                          aria-hidden
                        />
                        <span className={`truncate ${s.isOwner ? "font-semibold text-ink" : "text-ink-muted"}`}>
                          {s.label}{s.isOwner && " (You)"}
                        </span>
                      </button>
                    </th>
                    <td className="text-right tnum py-1.5 text-ink">{s.value}%</td>
                    <td className="text-right py-1.5"><DeltaBadge delta={s.delta} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
