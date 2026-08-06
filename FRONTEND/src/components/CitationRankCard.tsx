import { CitationRank } from "../lib/types";
import Favicon from "./ui/Favicon";
import { ArrowDown, ArrowUp, Info } from "lucide-react";

function Delta({ value }: { value: number | null }) {
  if (value === null || Math.abs(value) < 0.05) {
    return <span className="w-12 shrink-0 text-right text-[11px] text-ink-muted">—</span>;
  }
  const up = value > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`flex w-12 shrink-0 items-center justify-end gap-0.5 text-[11px] tnum
      ${up ? "text-green-600" : "text-red-600"}`}>
      <Icon size={10} />{Math.abs(value).toFixed(1)}
    </span>
  );
}

export default function CitationRankCard({ data }: { data: CitationRank }) {
  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5 flex flex-col">
      <div className="flex items-center gap-1.5 mb-1">
        <h3 className="text-sm font-semibold text-ink">Citation rank</h3>
        <span title="Where your domain sits among every domain AI engines cited this period."
              className="text-ink-muted cursor-help">
          <Info size={12} />
        </span>
      </div>
      <p className="text-xs text-ink-muted mb-3">
        Your position among all cited domains
      </p>

      <div className="flex items-baseline gap-3 mb-4">
        <span className="text-3xl font-bold text-ink tnum">
          {data.rank === null ? "--" : `#${data.rank}`}
        </span>
        {data.rank !== null && (
          <span className="text-xs text-ink-muted tnum">of {data.domainCount} domains</span>
        )}
      </div>

      {data.rows.length === 0 ? (
        <p className="py-8 text-center text-xs text-ink-muted">No citations in this period.</p>
      ) : (
        <ol className="flex-1 space-y-1 overflow-y-auto pr-1" style={{ maxHeight: 232 }}>
          {data.rows.map((r) => (
            <li
              key={r.domain}
              className={`flex items-center gap-2 rounded-md px-2 py-1.5 ${
                r.isOwned ? "bg-brand/5 ring-1 ring-brand/20" : ""
              }`}
            >
              <span className="w-6 shrink-0 text-[11px] text-ink-muted tnum">{r.rank}</span>
              <Favicon domain={r.domain} />
              <span className={`flex-1 min-w-0 truncate text-xs ${r.isOwned ? "font-semibold text-brand" : "text-ink"}`}>
                {r.domain}{r.isOwned && " (You)"}
              </span>
              <span className="w-12 shrink-0 text-right text-xs tnum text-ink">{r.share}%</span>
              <Delta value={r.delta} />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
