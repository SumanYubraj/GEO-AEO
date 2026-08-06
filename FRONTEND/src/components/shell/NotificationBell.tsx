import { useEffect, useRef, useState } from "react";
import { Bell } from "lucide-react";

// No notifications backend exists yet -- this is a presentational stub so the
// shell matches the docs' chrome layout without inventing an API. Revisit
// once a real notifications endpoint exists.
export default function NotificationBell() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, [open]);

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="p-2 rounded-md hover:bg-gray-50 text-ink-muted hover:text-ink transition-colors"
        aria-label="Notifications"
      >
        <Bell size={16} />
      </button>
      {open && (
        <div className="absolute right-0 mt-1 w-64 rounded-card border border-gray-200 bg-surface shadow-card p-4 z-20">
          <p className="text-sm font-medium text-ink mb-1">Notifications</p>
          <p className="text-xs text-ink-muted">No notifications yet.</p>
        </div>
      )}
    </div>
  );
}
