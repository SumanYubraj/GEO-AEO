import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../lib/auth";
import { useBrand } from "../../lib/brand";
import { Settings, LogOut } from "lucide-react";

export default function UserMenu() {
  const { me, logout } = useAuth();
  const { clearActiveBrand } = useBrand();
  const navigate = useNavigate();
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

  if (!me) return null;

  const handleLogout = () => {
    clearActiveBrand();
    logout();
    navigate("/login");
  };

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="h-8 w-8 rounded-full bg-brand text-white text-sm font-semibold flex items-center justify-center hover:opacity-90 transition-opacity"
        aria-label="Account menu"
      >
        {me.user.email.charAt(0).toUpperCase()}
      </button>

      {open && (
        <div className="absolute right-0 mt-1 w-56 rounded-card border border-gray-200 bg-surface shadow-card py-1 z-20">
          <div className="px-3 py-2 border-b border-gray-100">
            <p className="text-sm text-ink truncate">{me.user.email}</p>
            <p className="text-xs text-ink-muted truncate">{me.org.name}</p>
          </div>
          <button
            onClick={() => { setOpen(false); navigate("/settings/brand"); }}
            className="w-full flex items-center gap-2 px-3 py-2 text-left text-sm text-ink hover:bg-gray-50 transition-colors"
          >
            <Settings size={14} /> Brand settings
          </button>
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2 px-3 py-2 text-left text-sm text-red-600 hover:bg-red-50 transition-colors"
          >
            <LogOut size={14} /> Log out
          </button>
        </div>
      )}
    </div>
  );
}
