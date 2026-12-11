// Shared score/severity color scale -- used by AuditOverview (GEO Audit) and
// the Module A Visibility components, so every score bar/gauge in the app
// reads the same way instead of each component hand-rolling its own mapping.
export const gradeColor = (g: string): string =>
  ["A", "B"].includes(g) ? "text-green-600"
  : g === "C" ? "text-amber-600"
  : "text-red-500";

export const barColor = (s: number): string =>
  s >= 80 ? "bg-green-500" : s >= 60 ? "bg-amber-500" : "bg-red-500";

export const scoreColor = (s: number): string =>
  s >= 80 ? "text-green-600" : s >= 60 ? "text-amber-600" : "text-red-500";

// Hex equivalents for Recharts, which needs real color values, not Tailwind classes.
export const scoreHex = (s: number): string =>
  s >= 80 ? "#16a34a" : s >= 60 ? "#d97706" : "#ef4444";

export const sevStyle: Record<string, string> = {
  high: "border-red-200 bg-red-50",
  medium: "border-amber-200 bg-amber-50",
  low: "border-slate-200 bg-slate-50",
};

export const sevDot: Record<string, string> = {
  high: "bg-red-500", medium: "bg-amber-500", low: "bg-slate-400",
};

// ── Multi-series charts ──────────────────────────────────────────────────────
// Index 0 is the owned brand: it is always brand-blue and always a solid line.
// Every other series pairs a distinct hue with a distinct dash pattern, because
// colour alone fails for colour-blind readers (WCAG "color-not-only", and the
// PRD's own risk register raises the same point for the heat map).
export const SERIES_COLORS = [
  "#0088FE", "#FF8C00", "#06B6D4", "#7C3AED", "#BE185D", "#00A86B",
];

export const SERIES_DASH = ["", "6 3", "2 3", "8 3 2 3", "4 2", "10 4"];

export const seriesColor = (i: number): string => SERIES_COLORS[i % SERIES_COLORS.length];
export const seriesDash = (i: number): string => SERIES_DASH[i % SERIES_DASH.length];

// ── Competitor-matrix heat map (PRD § Heat-map Colour Scale) ─────────────────
// White (0%) → sky #BAE6FD (50%) → deep brand blue #1A56DB (100%), interpolated
// in HSL. White has no meaningful hue, so the lower half holds the sky hue and
// ramps saturation instead; that keeps the low end neutral without a grey cast.
const STOPS = [
  { t: 0, h: 208, s: 0, l: 100 },
  { t: 0.5, h: 208, s: 95, l: 86 },
  { t: 1, h: 208, s: 100, l: 50 },
];

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export function heatMapColor(value: number): { background: string; text: string } {
  const t = Math.max(0, Math.min(100, value)) / 100;
  const [from, to] = t <= STOPS[1].t ? [STOPS[0], STOPS[1]] : [STOPS[1], STOPS[2]];
  const local = (t - from.t) / (to.t - from.t || 1);
  const h = lerp(from.h, to.h, local);
  const s = lerp(from.s, to.s, local);
  const l = lerp(from.l, to.l, local);
  return {
    background: `hsl(${h.toFixed(0)} ${s.toFixed(0)}% ${l.toFixed(0)}%)`,
    // Flip to white type once the fill is dark enough that ink-on-blue would
    // drop below 4.5:1.
    text: l < 62 ? "#FFFFFF" : "#0F172A",
  };
}
