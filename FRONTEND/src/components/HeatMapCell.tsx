import { heatMapColor } from "../lib/colors";

// One heat-map swatch, shared by the Competitor Matrix and the Citation tab's
// domain table. Renders a plain div so either a table cell or a flex row can
// host it.
//
// The value is printed inside every swatch regardless of fill -- the PRD risk
// register calls this out specifically, because mid-range blues cannot be told
// apart by contrast alone.
export default function HeatMapCell({
  value, label, title, mentions, executions, unavailable,
}: {
  value: number;              // 0-100, drives the fill
  label?: string;             // overrides the printed text (defaults to "{value}%")
  title?: string;
  mentions?: number;
  executions?: number;
  unavailable?: boolean;
}) {
  if (unavailable) {
    return (
      <div
        title="Not queried — Google AI Overviews has no public API."
        className="h-9 min-w-[3rem] rounded-md border border-dashed border-gray-200 bg-gray-50/60
          flex items-center justify-center text-[11px] text-ink-muted"
      >
        n/a
      </div>
    );
  }

  const { background, text } = heatMapColor(value);
  const detail = mentions !== undefined && executions !== undefined
    ? `${mentions} of ${executions} answers`
    : undefined;

  return (
    <div
      title={title ?? [`${value}%`, detail].filter(Boolean).join(" · ")}
      className="h-9 min-w-[3rem] rounded-md border border-gray-100 flex items-center justify-center
        px-2 text-xs font-semibold tnum"
      style={{ backgroundColor: background, color: text }}
    >
      {label ?? `${value.toFixed(value % 1 === 0 ? 0 : 1)}%`}
    </div>
  );
}
