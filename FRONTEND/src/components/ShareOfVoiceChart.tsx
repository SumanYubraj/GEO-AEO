import { ShareOfVoice } from "../lib/types";
import { seriesColor } from "../lib/colors";
import DonutChart, { DonutSegment } from "./ui/DonutChart";
import { Info } from "lucide-react";

// A donut stops being readable past ~6 slices (and we track 11 brands), so the
// ring shows the leaders and folds the rest into "Others". The ranked list
// below is the complete, screen-reader-friendly version of the same data.
const MAX_SLICES = 5;
const OTHERS_COLOR = "#CBD5E1";

export default function ShareOfVoiceChart({ data }: { data: ShareOfVoice }) {
  const { rows, totalMentions, yourRank, yourShare, brandCount } = data;

  if (totalMentions === 0) {
    return (
      <section className="bg-surface rounded-card border border-gray-100 shadow-card p-8 text-center">
        <h3 className="text-sm font-semibold text-ink mb-1">Share of voice</h3>
        <p className="text-sm text-ink-muted">
          No brand mentions recorded yet — run AI Visibility to see how the category splits.
        </p>
      </section>
    );
  }

  const leaders = rows.slice(0, MAX_SLICES);
  const others = rows.slice(MAX_SLICES);
  const othersTotal = others.reduce((sum, r) => sum + r.shareOfVoice, 0);

  const segments: DonutSegment[] = leaders.map((r, i) => ({
    key: r.brand,
    value: r.shareOfVoice,
    // Your brand is always brand-blue; everyone else takes the next hue along.
    color: r.isOwner ? seriesColor(0) : seriesColor(i + 1),
    label: r.brand,
  }));
  if (othersTotal > 0) {
    segments.push({ key: "__others", value: othersTotal, color: OTHERS_COLOR, label: `Others (${others.length})` });
  }

  const colorFor = (brand: string) =>
    segments.find((s) => s.key === brand)?.color ?? OTHERS_COLOR;

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <div className="flex items-center gap-1.5 mb-4">
        <h3 className="text-sm font-semibold text-ink">Share of voice</h3>
        <span
          title="Every mention of a tracked brand across all AI answers in this period, divided by brand."
          className="text-ink-muted cursor-help"
        >
          <Info size={12} />
        </span>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-6">
        <div className="shrink-0">
          <DonutChart
            segments={segments}
            centerValue={`${yourShare}%`}
            centerLabel={yourRank ? `#${yourRank} of ${brandCount}` : undefined}
          />
        </div>

        <ol className="flex-1 min-w-0 w-full space-y-2 max-h-56 overflow-y-auto pr-1">
          {rows.map((r) => (
            <li key={r.brand} className="flex items-center gap-2.5">
              <span
                className="h-2.5 w-2.5 rounded-sm shrink-0"
                style={{ backgroundColor: colorFor(r.brand) }}
                aria-hidden
              />
              <span className="w-5 text-[11px] text-ink-muted tnum shrink-0">#{r.rank}</span>
              <span className={`flex-1 min-w-0 truncate text-sm ${r.isOwner ? "font-semibold text-ink" : "text-ink-muted"}`}>
                {r.brand}{r.isOwner && " (You)"}
              </span>
              <span className="w-24 shrink-0 h-1.5 rounded-full bg-gray-100 overflow-hidden" aria-hidden>
                <span
                  className="block h-full rounded-full"
                  style={{ width: `${r.shareOfVoice}%`, backgroundColor: colorFor(r.brand) }}
                />
              </span>
              <span className={`w-12 text-right text-xs tnum shrink-0 ${r.isOwner ? "font-bold text-ink" : "text-ink-muted"}`}>
                {r.shareOfVoice}%
              </span>
            </li>
          ))}
        </ol>
      </div>

      <p className="mt-4 pt-3 border-t border-gray-100 text-[11px] text-ink-muted tnum">
        {totalMentions} tracked mention{totalMentions === 1 ? "" : "s"} across {brandCount} brands
      </p>
    </section>
  );
}
