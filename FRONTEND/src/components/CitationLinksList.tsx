import { useMemo, useState } from "react";
import { CitationEntry } from "../lib/types";
import { badgeClass, platformLabel, relativeDay, urlPath } from "../lib/citationStyles";
import Favicon from "./ui/Favicon";
import { ExternalLink, Search } from "lucide-react";

const PAGE_SIZE = 30;

// Full transparency list, distinct from the Top Citation Domains table above:
// that one groups by domain, this one is every individual cited URL (one row
// per citation event), so nothing that fed the numbers on this tab is hidden.
export default function CitationLinksList({ rows }: { rows: CitationEntry[] }) {
  const [search, setSearch] = useState("");
  const [visible, setVisible] = useState(PAGE_SIZE);

  const filtered = useMemo(() => {
    if (!search) return rows;
    const q = search.toLowerCase();
    return rows.filter((r) => r.domain.toLowerCase().includes(q) || r.url.toLowerCase().includes(q));
  }, [rows, search]);

  const shown = filtered.slice(0, visible);

  return (
    <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-ink">All cited links</h3>
          <p className="mt-0.5 text-xs text-ink-muted tnum">
            Every individual URL considered while building this tab's numbers · {rows.length} total
          </p>
        </div>
        <div className="relative">
          <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-muted" />
          <input
            value={search}
            onChange={(e) => { setSearch(e.target.value); setVisible(PAGE_SIZE); }}
            placeholder="Search links…"
            aria-label="Search cited links"
            className="w-52 rounded-md border border-gray-200 py-1.5 pl-7 pr-3 text-xs
              focus:outline-none focus:ring-2 focus:ring-brand/30"
          />
        </div>
      </header>

      {filtered.length === 0 ? (
        <p className="py-6 text-center text-xs text-ink-muted">
          {search ? `No link matches "${search}".` : "No citations recorded for this period."}
        </p>
      ) : (
        <>
          <ul className="divide-y divide-gray-50">
            {shown.map((r, i) => (
              <li key={`${r.url}-${r.executedAt}-${i}`}>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group flex items-center gap-3 py-2.5 transition-colors hover:bg-gray-50/60 -mx-1 px-1 rounded"
                >
                  <Favicon domain={r.domain} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs text-ink">
                      <span className="font-medium">{r.domain}</span>
                      <span className="text-ink-muted">{urlPath(r.url)}</span>
                    </p>
                    <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-ink-muted">
                      {platformLabel(r.platform)} · {relativeDay(r.executedAt)}
                      {r.isPrimaryMention && <span className="text-brand">· primary mention</span>}
                    </p>
                  </div>
                  <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium capitalize ${badgeClass(r.citationCategory)}`}>
                    {r.citationCategory}
                  </span>
                  <span className="shrink-0 rounded bg-gray-100 px-1.5 py-0.5 text-[10px] font-medium capitalize text-ink-muted">
                    {r.type.replace("_", " ")}
                  </span>
                  <ExternalLink size={12} className="shrink-0 text-ink-muted opacity-0 transition-opacity group-hover:opacity-100" />
                </a>
              </li>
            ))}
          </ul>

          {visible < filtered.length && (
            <button
              onClick={() => setVisible((v) => v + PAGE_SIZE)}
              className="mt-3 text-xs font-medium text-brand hover:underline"
            >
              Show {Math.min(PAGE_SIZE, filtered.length - visible)} more ({filtered.length - visible} remaining)
            </button>
          )}
        </>
      )}
    </section>
  );
}
