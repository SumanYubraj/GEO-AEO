import { useAuth } from "../../lib/auth";

export default function QuotaBadge() {
  const { me } = useAuth();
  if (!me) return null;

  const { monthlyRunsUsed: used, monthlyRunsLimit: limit } = me.org;
  const pct = limit > 0 ? used / limit : 0;
  const colour =
    pct >= 1 ? "bg-red-50 text-red-700"
    : pct >= 0.8 ? "bg-amber-50 text-amber-700"
    : "bg-gray-100 text-ink-muted";

  return (
    <span className={`hidden md:inline-flex items-center text-xs font-medium px-2.5 py-1 rounded-full tnum ${colour}`}>
      {used}/{limit} analysis runs
    </span>
  );
}
