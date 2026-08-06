import { MissedCoverage, TopPromptMovers } from "../lib/types";
import { platformLabel } from "../lib/citationStyles";
import Favicon from "./ui/Favicon";
import { ExternalLink, Info, TrendingDown, TrendingUp } from "lucide-react";

const TITLE_MAX = 50;
const truncate = (s: string) => (s.length > TITLE_MAX ? `${s.slice(0, TITLE_MAX - 1)}…` : s);

// Rendered side-by-side per the PRD. Both answer "what should I go do about
// this?", which is why they sit together rather than in separate cards.
export function TopPromptMoversPanel({
  data, onOpenPrompt,
}: {
  data: TopPromptMovers;
  onOpenPrompt?: (promptId: string) => void;
}) {
  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <div className="flex items-center gap-1.5 mb-1">
        <h3 className="text-sm font-semibold text-ink">Top prompt movers</h3>
        <span title="Prompts with the biggest citation share change vs. the previous period."
              className="text-ink-muted cursor-help">
          <Info size={12} />
        </span>
      </div>
      <p className="text-xs text-ink-muted mb-3 tnum">
        Only prompts that moved by {data.threshold}% or more
      </p>

      {data.rows.length === 0 ? (
        <p className="py-8 text-center text-xs text-ink-muted">
          No prompt moved by {data.threshold}% or more in this period.
        </p>
      ) : (
        <ul className="space-y-1.5 overflow-y-auto pr-1" style={{ maxHeight: 240 }}>
          {data.rows.map((m) => {
            const up = m.delta >= 0;
            const Icon = up ? TrendingUp : TrendingDown;
            return (
              <li key={m.promptId}>
                <button
                  onClick={() => onOpenPrompt?.(m.promptId)}
                  disabled={!onOpenPrompt}
                  className="flex w-full items-center gap-2.5 rounded-md border border-gray-100 px-2.5 py-2
                    text-left transition-colors enabled:hover:bg-gray-50 disabled:cursor-default"
                >
                  <Icon size={13} className={`shrink-0 ${up ? "text-green-600" : "text-red-500"}`} />
                  <span className="flex-1 min-w-0 truncate text-xs text-ink">{m.text}</span>
                  <span className={`shrink-0 text-xs font-bold tnum ${up ? "text-green-600" : "text-red-500"}`}>
                    {up ? "+" : ""}{m.delta}%
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export function MissedCoveragePanel({ data }: { data: MissedCoverage }) {
  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <div className="flex items-center gap-1.5 mb-1">
        <h3 className="text-sm font-semibold text-ink">Missed coverage opportunities</h3>
        <span title="Pages cited by AI in answers where your brand was not mentioned."
              className="text-ink-muted cursor-help">
          <Info size={12} />
        </span>
      </div>
      <p className="text-xs text-ink-muted mb-3">
        Pages winning the answers you are absent from
      </p>

      {data.rows.length === 0 ? (
        <p className="py-8 text-center text-xs text-ink-muted">
          Nothing here — every answer with a citation also mentioned your brand.
        </p>
      ) : (
        <ul className="space-y-1.5 overflow-y-auto pr-1" style={{ maxHeight: 240 }}>
          {data.rows.map((r) => (
            <li key={r.url}>
              <a
                href={r.url}
                target="_blank"
                rel="noreferrer"
                className="group flex items-center gap-2.5 rounded-md border border-gray-100 px-2.5 py-2
                  transition-colors hover:bg-gray-50"
              >
                <Favicon domain={r.domain} />
                <span className="flex-1 min-w-0">
                  <span className="block truncate text-xs text-ink">{truncate(r.title)}</span>
                  <span className="block truncate text-[11px] text-ink-muted">
                    {r.domain} · {r.platforms.map(platformLabel).join(", ")}
                  </span>
                </span>
                <span className="shrink-0 text-xs font-semibold text-ink-muted tnum">{r.citations}</span>
                <ExternalLink size={11} className="shrink-0 text-ink-muted opacity-0 transition-opacity group-hover:opacity-100" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
