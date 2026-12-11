import { useState } from "react";
import { NavLink } from "react-router-dom";
import { Sparkles, Globe, Settings, ChevronsLeft, ChevronsRight } from "lucide-react";
import AurigaLogo from "../ui/AurigaLogo";

// GEO Audit comes first: its "Re-run Audit" button is now the single trigger
// for the whole product (crawl + authority + AI Visibility), so it's the
// natural entry point. Visibility is where those results get read afterward.
const NAV = [
  { to: "/dashboard/geo-audit", label: "GEO Audit", icon: Globe },
  { to: "/dashboard/visibility", label: "Visibility", icon: Sparkles },
  { to: "/settings/brand", label: "Brand settings", icon: Settings },
];

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <aside
      className={`hidden sm:flex flex-col shrink-0 border-r border-gray-100 bg-white transition-all duration-200
        ${collapsed ? "w-16" : "w-56"}`}
    >
      <div className="h-14 flex items-center px-4 border-b border-gray-100">
        {collapsed
          ? <img src="/favicon.svg" alt="Auriga GEO" className="h-6 w-6 mx-auto" />
          : <AurigaLogo height={22} />}
      </div>

      <nav className="flex-1 py-3 space-y-0.5 px-2">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors
              ${isActive ? "bg-brand/10 text-brand" : "text-ink-muted hover:bg-gray-50 hover:text-ink"}`
            }
            title={collapsed ? label : undefined}
          >
            <Icon size={16} className="flex-shrink-0" />
            {!collapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      <button
        onClick={() => setCollapsed((v) => !v)}
        className="flex items-center gap-2 px-3 py-3 text-xs text-ink-muted hover:text-ink border-t border-gray-100 transition-colors"
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        {collapsed ? <ChevronsRight size={14} /> : <><ChevronsLeft size={14} /> Collapse</>}
      </button>
    </aside>
  );
}
