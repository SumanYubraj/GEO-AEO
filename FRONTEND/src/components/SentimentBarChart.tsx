import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { SentimentSummary } from "../lib/types";
import { FlaskConical } from "lucide-react";

// PRD § Sentiment Sub-view colours, which are also the tailwind data-semantic
// tokens: positive #166534 / neutral #9CA3AF / negative #991B1B.
const SERIES = [
  { key: "positive", label: "Positive", color: "#166534" },
  { key: "neutral", label: "Neutral", color: "#9CA3AF" },
  { key: "negative", label: "Negative", color: "#991B1B" },
];

export default function SentimentBarChart({ data }: { data: SentimentSummary }) {
  if (!data.enabled) {
    return (
      <div className="rounded-md border border-dashed border-gray-200 bg-gray-50/60 p-8 text-center">
        <FlaskConical size={20} className="mx-auto mb-2 text-ink-muted" />
        <p className="text-sm font-medium text-ink mb-1">Sentiment is in Beta and currently off</p>
        <p className="mx-auto max-w-md text-xs text-ink-muted">
          {data.disabledReason ??
            "Enable SENTIMENT_BETA_ENABLED in the backend once the classifier has been evaluated."}
        </p>
      </div>
    );
  }

  const rows = data.rows.filter((r) => r.total > 0);
  if (rows.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-ink-muted">
        No classified mentions in this period yet.
      </p>
    );
  }

  return (
    <>
      <div style={{ width: "100%", height: Math.max(240, rows.length * 46) }}>
        <ResponsiveContainer>
          <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 16, top: 4 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#F1F5F9" />
            <XAxis
              type="number" allowDecimals={false}
              tick={{ fontSize: 11, fill: "#64748B" }}
              label={{ value: "Mentions", position: "insideBottom", offset: -2, fontSize: 11, fill: "#64748B" }}
            />
            <YAxis
              type="category" dataKey="brand" width={120}
              tick={{ fontSize: 12, fill: "#0F172A" }}
            />
            <Tooltip
              cursor={{ fill: "#F8FAFC" }}
              contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }}
            />
            <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
            {SERIES.map((s) => (
              <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color} barSize={9} radius={[0, 2, 2, 0]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-[11px] text-ink-muted">
        Counted per answer that named the brand. An answer can name several brands, so totals overlap.
      </p>
    </>
  );
}
