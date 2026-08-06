import { LucideIcon } from "lucide-react";
import { ReactNode } from "react";

interface PageHeaderProps {
  icon: LucideIcon;
  title: string;
  subtitle?: string;
  children?: ReactNode; // right-side actions -- kept per-page (not hoisted to
                        // the global TopBar) since the trigger/re-run button's
                        // disabled/spinner state is already page-local logic.
}

export default function PageHeader({ icon: Icon, title, subtitle, children }: PageHeaderProps) {
  return (
    <div className="flex items-center justify-between gap-4 pb-4 mb-6 border-b border-gray-200 flex-wrap">
      <div className="flex items-center gap-3">
        <Icon size={18} className="text-brand" />
        <span className="font-semibold text-ink text-sm">{title}</span>
        {subtitle && <span className="text-xs text-ink-muted hidden sm:block">{subtitle}</span>}
      </div>
      {children && <div className="flex items-center gap-3 flex-wrap">{children}</div>}
    </div>
  );
}
