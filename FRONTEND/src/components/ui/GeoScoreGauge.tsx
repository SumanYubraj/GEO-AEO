// SVG radial gauge (PRD § UI Component Library "GeoScoreGauge") -- a 270°
// speedometer-style arc, coloured by grade band, with the numeric score always
// printed at centre. Per the design skill's own gauge guidance: never rely on
// arc position/colour alone, always show the value as text beside/within it.
const SWEEP = 270;         // degrees
const START_ANGLE = 135;   // degrees, so the gap sits at the bottom

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function arcPath(cx: number, cy: number, r: number, startDeg: number, endDeg: number) {
  const start = polarToCartesian(cx, cy, r, endDeg);
  const end = polarToCartesian(cx, cy, r, startDeg);
  const largeArc = endDeg - startDeg <= 180 ? 0 : 1;
  return `M ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 0 ${end.x} ${end.y}`;
}

export default function GeoScoreGauge({
  score, grade, gradeLabel, color, size = 176, thickness = 16,
}: {
  score: number;       // 0-100
  grade: string;
  gradeLabel: string;
  color: string;       // grade arc colour, from the backend (matches PRD table)
  size?: number;
  thickness?: number;
}) {
  const cx = size / 2;
  const cy = size / 2;
  const r = (size - thickness) / 2;
  const fillEnd = START_ANGLE + (Math.max(0, Math.min(100, score)) / 100) * SWEEP;

  return (
    <div className="inline-flex flex-col items-center" role="img" aria-label={`GEO score ${score} out of 100, grade ${grade} (${gradeLabel})`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <path
          d={arcPath(cx, cy, r, START_ANGLE, START_ANGLE + SWEEP)}
          fill="none" stroke="#F1F5F9" strokeWidth={thickness} strokeLinecap="round"
        />
        {score > 0 && (
          <path
            d={arcPath(cx, cy, r, START_ANGLE, fillEnd)}
            fill="none" stroke={color} strokeWidth={thickness} strokeLinecap="round"
          />
        )}
        <text x="50%" y="47%" textAnchor="middle" dominantBaseline="middle"
              className="fill-ink font-bold tnum" style={{ fontSize: size * 0.24 }}>
          {score}
        </text>
        <text x="50%" y="63%" textAnchor="middle" dominantBaseline="middle"
              className="fill-ink-muted" style={{ fontSize: size * 0.07 }}>
          out of 100
        </text>
      </svg>
      <span
        className="-mt-2 rounded-full px-3 py-1 text-sm font-bold text-white"
        style={{ backgroundColor: color }}
      >
        {grade} · {gradeLabel}
      </span>
    </div>
  );
}
