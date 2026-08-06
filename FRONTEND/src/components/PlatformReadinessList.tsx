import { PlatformReadinessRow, PlatformReadinessStatus } from "../lib/types";
import { AlertOctagon, CheckCircle2, Circle, MinusCircle } from "lucide-react";

// PRD § Platform Readiness Section: blocked (red) / not_ready (orange) /
// partial (yellow) / ready (green).
const STATUS_META: Record<PlatformReadinessStatus, { label: string; className: string; icon: typeof CheckCircle2 }> = {
  blocked:   { label: "Blocked",   className: "bg-red-50 text-red-700",       icon: AlertOctagon },
  not_ready: { label: "Not ready", className: "bg-orange-50 text-orange-700", icon: MinusCircle },
  partial:   { label: "Partial",   className: "bg-amber-50 text-amber-700",   icon: Circle },
  ready:     { label: "Ready",     className: "bg-green-50 text-green-700",   icon: CheckCircle2 },
};

export default function PlatformReadinessList({ rows }: { rows: PlatformReadinessRow[] }) {
  return (
    <ul className="divide-y divide-gray-50">
      {rows.map((r) => {
        const meta = STATUS_META[r.status] ?? STATUS_META.not_ready;
        const Icon = meta.icon;
        return (
          <li key={r.platform} className="flex items-center gap-3 py-3">
            <span className="w-36 shrink-0 text-sm font-medium text-ink">{r.label}</span>
            <span className={`flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${meta.className}`}>
              <Icon size={11} /> {meta.label}
            </span>
            <span className="min-w-0 flex-1 text-xs leading-relaxed text-ink-muted">{r.reason}</span>
          </li>
        );
      })}
    </ul>
  );
}
