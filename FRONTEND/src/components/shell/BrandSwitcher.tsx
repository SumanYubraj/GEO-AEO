import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useBrand } from "../../lib/brand";
import { ChevronDown, Check, Plus } from "lucide-react";

function BrandAvatar({ name, logoUrl }: { name: string; logoUrl: string | null }) {
  if (logoUrl) {
    return <img src={logoUrl} alt="" className="h-6 w-6 rounded-md object-cover flex-shrink-0" />;
  }
  return (
    <span className="h-6 w-6 rounded-md bg-brand/10 text-brand text-xs font-semibold flex items-center justify-center flex-shrink-0">
      {name.charAt(0).toUpperCase()}
    </span>
  );
}

export default function BrandSwitcher() {
  const { brands, brand, setBrandId } = useBrand();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!brand) return null;

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 px-2 py-1.5 rounded-md hover:bg-gray-50 transition-colors"
      >
        <BrandAvatar name={brand.name} logoUrl={brand.logoUrl} />
        <span className="text-sm font-medium text-ink hidden sm:block max-w-[140px] truncate">{brand.name}</span>
        <ChevronDown size={14} className="text-ink-muted" />
      </button>

      {open && (
        <div className="absolute left-0 mt-1 w-64 rounded-card border border-gray-200 bg-surface shadow-card py-1 z-20">
          {brands.map((b) => (
            <button
              key={b.id}
              onClick={() => { setBrandId(b.id); setOpen(false); }}
              className="w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-gray-50 transition-colors"
            >
              <BrandAvatar name={b.name} logoUrl={b.logoUrl} />
              <span className="flex-1 min-w-0">
                <span className="block text-sm text-ink truncate">{b.name}</span>
                <span className="block text-xs text-ink-muted truncate">{b.domain}</span>
              </span>
              {b.id === brand.id && <Check size={14} className="text-brand flex-shrink-0" />}
            </button>
          ))}
          <div className="border-t border-gray-100 mt-1 pt-1">
            <button
              onClick={() => { setOpen(false); navigate("/setup/brand"); }}
              className="w-full flex items-center gap-2 px-3 py-2 text-left text-sm text-brand hover:bg-brand/5 transition-colors"
            >
              <Plus size={14} /> Add brand
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
