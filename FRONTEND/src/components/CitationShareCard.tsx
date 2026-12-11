import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CitationShare } from "../lib/types";
import { ArrowDown, ArrowUp, Info, Minus } from "lucide-react";

const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function Delta({ value }: { value: number | null }) {
  if (value === null) {
    return <span className="text-xs text-ink-muted">no prior period</span>;
  }
  if (Math.abs(value) < 0.005) {
    return (
      <span className="inline-flex items-center gap-0.5 rounded-full bg-gray-100 px-2 py-0.5 text-xs text-ink-muted tnum">
        <Minus size={11} /> 0.00
      </span>
    );
  }
  const up = value > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-xs font-medium tnum
      ${up ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"}`}>
      <Icon size={11} />{Math.abs(value).toFixed(2)}
    </span>
  );
}

export default function CitationShareCard({ data }: { data: CitationShare }) {
  const [showCurrent, setShowCurrent] = useState(true);
  const [showPrevious, setShowPrevious] = useState(true);

  // The two periods have different calendar dates, so they're aligned by
  // position (day 1 vs day 1) rather than by date — that's the only way an
  // overlay comparison reads correctly.
  const length = Math.max(data.current.length, data.previous.length);
  const chartData = Array.from({ length }, (_, i) => ({
    date: data.current[i]?.date ?? data.previous[i]?.date ?? String(i),
    current: data.current[i]?.value ?? null,
    previous: data.previous[i]?.value ?? null,
  }));

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <div className="flex items-center gap-1.5 mb-1">
        <h3 className="text-sm font-semibold text-ink">Citation share</h3>
        <span title="Citations referencing your domain ÷ all citations in the period." className="text-ink-muted cursor-help">
          <Info size={12} />
        </span>
      </div>
      <p className="text-xs text-ink-muted mb-3">
        How often <span className="font-medium text-ink">{data.domain}</span> is cited in AI-generated answers
      </p>

      <div className="flex items-baseline gap-3 mb-1">
        <span className="text-3xl font-bold text-ink tnum">{data.value.toFixed(2)}%</span>
        <Delta value={data.delta} />
      </div>
      <p className="text-[11px] text-ink-muted tnum mb-4">
        {data.citations} of {data.totalCitations} citations
      </p>

      {chartData.length < 2 ? (
        <p className="py-8 text-center text-xs text-ink-muted">
          One day of data so far — the trend line appears from the second run onwards.
        </p>
      ) : (
        <>
          <div className="flex items-center gap-4 mb-2">
            <label className="flex items-center gap-1.5 text-[11px] text-ink-muted cursor-pointer">
              <input type="checkbox" checked={showCurrent} onChange={(e) => setShowCurrent(e.target.checked)}
                     className="accent-[#0A74E0]" />
              <span className="inline-block h-0.5 w-4 rounded bg-brand" aria-hidden /> Current period
            </label>
            <label className="flex items-center gap-1.5 text-[11px] text-ink-muted cursor-pointer">
              <input type="checkbox" checked={showPrevious} onChange={(e) => setShowPrevious(e.target.checked)}
                     className="accent-[#94A3B8]" />
              <span className="inline-block h-0.5 w-4 rounded border-t-2 border-dashed border-slate-400" aria-hidden />
              Previous period
            </label>
          </div>

          <div style={{ width: "100%", height: 180 }}>
            <ResponsiveContainer>
              <LineChart data={chartData} margin={{ left: -16, right: 12, top: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                <XAxis dataKey="date" tickFormatter={shortDate} tick={{ fontSize: 11, fill: "#64748B" }} />
                <YAxis tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748B" }} />
                <Tooltip
                  labelFormatter={(d: string) => new Date(d).toLocaleDateString()}
                  formatter={(v: number, name: string) => [`${v}%`, name]}
                  contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }}
                />
                {showCurrent && (
                  <Line dataKey="current" name="Current" type="monotone" stroke="#0A74E0"
                        strokeWidth={2} dot={{ r: 2 }} connectNulls />
                )}
                {showPrevious && (
                  <Line dataKey="previous" name="Previous" type="monotone" stroke="#94A3B8"
                        strokeWidth={1.75} strokeDasharray="5 4" dot={false} connectNulls />
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </section>
  );
}
