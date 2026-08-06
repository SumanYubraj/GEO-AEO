import { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown, Search } from "lucide-react";

export interface MultiSelectOption {
  value: string;
  label: string;
  count?: number;
}

// Reusable multi-select with optional search (PRD § UI Component Library
// "MultiSelectDropdown"). An empty selection means "all" — never "none" — so an
// untouched filter can't silently blank the page.
export default function MultiSelectDropdown({
  label, options, selected, onChange, searchable = false, allLabel = "All",
}: {
  label: string;
  options: MultiSelectOption[];
  selected: string[];
  onChange: (values: string[]) => void;
  searchable?: boolean;
  allLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const toggle = (value: string) =>
    onChange(selected.includes(value) ? selected.filter((v) => v !== value) : [...selected, value]);

  const visible = query
    ? options.filter((o) => o.label.toLowerCase().includes(query.toLowerCase()))
    : options;

  const summary = selected.length === 0
    ? allLabel
    : selected.length === 1
      ? options.find((o) => o.value === selected[0])?.label ?? `${selected.length}`
      : `${selected.length} selected`;

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={listId}
        className={`flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs transition-colors
          focus:outline-none focus:ring-2 focus:ring-brand
          ${selected.length > 0
            ? "border-brand/40 bg-brand/5 text-brand font-medium"
            : "border-gray-200 bg-surface text-ink-muted hover:text-ink"}`}
      >
        <span className="text-ink-muted">{label}:</span>
        <span className={selected.length > 0 ? "text-brand" : "text-ink"}>{summary}</span>
        <ChevronDown size={12} className={`transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          id={listId}
          role="listbox"
          aria-multiselectable
          aria-label={label}
          className="absolute z-40 mt-1 min-w-[13rem] max-h-72 overflow-y-auto rounded-md border
            border-gray-200 bg-surface shadow-lg p-1"
        >
          {searchable && (
            <div className="relative p-1">
              <Search size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search…"
                className="w-full rounded border border-gray-200 pl-7 pr-2 py-1 text-xs
                  focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
            </div>
          )}

          {selected.length > 0 && (
            <button
              onClick={() => onChange([])}
              className="w-full text-left px-2 py-1.5 text-[11px] text-brand hover:bg-gray-50 rounded"
            >
              Clear selection
            </button>
          )}

          {visible.length === 0 ? (
            <p className="px-2 py-2 text-[11px] text-ink-muted">No matches.</p>
          ) : visible.map((opt) => {
            const on = selected.includes(opt.value);
            return (
              <button
                key={opt.value}
                role="option"
                aria-selected={on}
                onClick={() => toggle(opt.value)}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs
                  hover:bg-gray-50 transition-colors"
              >
                <span className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded border
                  ${on ? "border-brand bg-brand text-white" : "border-gray-300"}`}>
                  {on && <Check size={10} strokeWidth={3} />}
                </span>
                <span className="flex-1 min-w-0 truncate text-ink">{opt.label}</span>
                {opt.count !== undefined && (
                  <span className="shrink-0 text-[10px] text-ink-muted tnum">{opt.count}</span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
