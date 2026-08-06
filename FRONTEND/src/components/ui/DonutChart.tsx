// Reusable SVG donut ring (PRD § UI Component Library "DonutChart").
//
// Hand-rolled rather than Recharts <Pie> because the PRD asks for a two-line
// composed centre label ("{share}%" over "#N of M"), which Recharts can only
// approximate with an absolutely-positioned overlay.
export interface DonutSegment {
  key: string;
  value: number;      // any positive unit; segments are normalised internally
  color: string;
  label: string;
}

export default function DonutChart({
  segments, centerValue, centerLabel, size = 168, thickness = 22,
}: {
  segments: DonutSegment[];
  centerValue: string;
  centerLabel?: string;
  size?: number;
  thickness?: number;
}) {
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  const total = segments.reduce((sum, s) => sum + s.value, 0);

  let offset = 0;
  const arcs = segments
    .filter((s) => s.value > 0)
    .map((s) => {
      const fraction = s.value / total;
      const arc = {
        ...s,
        dash: `${fraction * circumference} ${circumference}`,
        // Negative rotation because SVG strokes run clockwise from 3 o'clock;
        // the -90deg group rotation below puts the first segment at 12 o'clock.
        offset: -offset * circumference,
        percent: fraction * 100,
      };
      offset += fraction;
      return arc;
    });

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label={`Share of voice: ${centerValue}${centerLabel ? `, ${centerLabel}` : ""}`}
    >
      <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke="#F1F5F9" strokeWidth={thickness}
        />
        {arcs.map((a) => (
          <circle
            key={a.key}
            cx={size / 2} cy={size / 2} r={radius}
            fill="none"
            stroke={a.color}
            strokeWidth={thickness}
            strokeDasharray={a.dash}
            strokeDashoffset={a.offset}
          >
            <title>{`${a.label}: ${a.percent.toFixed(1)}%`}</title>
          </circle>
        ))}
      </g>
      <text
        x="50%" y={centerLabel ? "46%" : "50%"}
        textAnchor="middle" dominantBaseline="middle"
        className="fill-ink font-bold tnum" style={{ fontSize: 26 }}
      >
        {centerValue}
      </text>
      {centerLabel && (
        <text
          x="50%" y="60%"
          textAnchor="middle" dominantBaseline="middle"
          className="fill-ink-muted tnum" style={{ fontSize: 12 }}
        >
          {centerLabel}
        </text>
      )}
    </svg>
  );
}
