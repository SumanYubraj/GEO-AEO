import { DomainSort, TopCitationDomains } from "../lib/types";
import { badgeClass, relativeDay } from "../lib/citationStyles";
import Favicon from "./ui/Favicon";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";

const SORTS: { value: DomainSort; label: string }[] = [
  { value: "recent", label: "Most recent" },
  { value: "context", label: "Context mentions" },
  { value: "primary", label: "Primary mentions" },
];

const TYPE_LABEL: Record<string, string> = {
  website: "Website", video: "Video", social_post: "Social post",
  document: "Document", blog: "Blog", news: "News",
};

function Delta({ value }: { value: number | null }) {
  if (value === null || Math.abs(value) < 0.05) {
    return <span className="text-[11px] text-ink-muted">—</span>;
  }
  const up = value > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 text-[11px] tnum ${up ? "text-green-600" : "text-red-600"}`}>
      <Icon size={10} />{Math.abs(value).toFixed(1)}
    </span>
  );
}

export default function CitationDomainsTable({
  data, sortBy, search, onSortChange, onSearchChange, onPageChange,
}: {
  data: TopCitationDomains;
  sortBy: DomainSort;
  search: string;
  onSortChange: (value: DomainSort) => void;
  onSearchChange: (value: string) => void;
  onPageChange: (page: number) => void;
}) {
  const start = (data.page - 1) * data.perPage;

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-100 p-5 pb-4">
        <div>
          <h3 className="text-sm font-semibold text-ink">Top citation domains</h3>
          <p className="text-xs text-ink-muted tnum mt-0.5">
            {data.total} domain{data.total === 1 ? "" : "s"} · {data.totalCitations} citations
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="domainSort" className="sr-only">Sort by</label>
          <select
            id="domainSort"
            value={sortBy}
            onChange={(e) => onSortChange(e.target.value as DomainSort)}
            className="rounded-md border border-gray-200 bg-surface px-2 py-1.5 text-xs text-ink
              focus:outline-none focus:ring-2 focus:ring-brand"
          >
            {SORTS.map((s) => <option key={s.value} value={s.value}>Sort: {s.label}</option>)}
          </select>
          <div className="relative">
            <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-muted" />
            <input
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search domains…"
              aria-label="Search domains"
              className="w-44 rounded-md border border-gray-200 py-1.5 pl-7 pr-3 text-xs
                focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>
        </div>
      </header>

      {data.rows.length === 0 ? (
        <p className="p-8 text-center text-sm text-ink-muted">
          {search ? `No domain matches "${search}".` : "No citations recorded for this period."}
        </p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="text-[11px] uppercase tracking-wide text-ink-muted">
                  <th scope="col" className="w-12 px-5 py-2 text-left font-medium">Rank</th>
                  <th scope="col" className="px-2 py-2 text-left font-medium">Domain</th>
                  <th scope="col" className="w-28 px-2 py-2 text-left font-medium">Type</th>
                  <th scope="col" className="w-24 px-2 py-2 text-right font-medium"
                      aria-sort={sortBy === "context" ? "descending" : "none"}>Context</th>
                  <th scope="col" className="w-24 px-2 py-2 text-right font-medium"
                      aria-sort={sortBy === "primary" ? "descending" : "none"}>Primary</th>
                  <th scope="col" className="w-28 px-5 py-2 text-right font-medium">Share</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr
                    key={r.domain}
                    className={`border-t border-gray-50 ${r.isOwned ? "bg-brand/[0.04]" : "hover:bg-gray-50/60"}`}
                  >
                    <td className="px-5 py-2 text-xs text-ink-muted tnum">{r.rank}</td>
                    <th scope="row" className="px-2 py-2 text-left font-normal">
                      <a
                        href={r.sampleUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="flex min-w-0 items-center gap-2 hover:underline"
                      >
                        <Favicon domain={r.domain} />
                        <span className={`truncate text-xs ${r.isOwned ? "font-semibold text-brand" : "text-ink"}`}>
                          {r.domain}{r.isOwned && " (You)"}
                        </span>
                      </a>
                      {r.lastCitedAt && (
                        <span className="block pl-[22px] text-[10px] text-ink-muted">
                          {relativeDay(r.lastCitedAt)}
                        </span>
                      )}
                    </th>
                    <td className="px-2 py-2">
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${badgeClass(r.category)}`}>
                        {TYPE_LABEL[r.type] ?? r.type}
                      </span>
                    </td>
                    <td className="px-2 py-2 text-right text-xs text-ink tnum">{r.contextMentions}</td>
                    <td className="px-2 py-2 text-right text-xs text-ink tnum">{r.primaryMentions}</td>
                    <td className="px-5 py-2 text-right">
                      <span className="text-xs font-semibold text-ink tnum">{r.share}%</span>
                      <span className="ml-1.5"><Delta value={r.delta} /></span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {data.totalPages > 1 && (
            <footer className="flex items-center justify-between border-t border-gray-100 px-5 py-3">
              <p className="text-[11px] text-ink-muted tnum">
                {start + 1}–{start + data.rows.length} of {data.total}
              </p>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => onPageChange(data.page - 1)}
                  disabled={data.page <= 1}
                  aria-label="Previous page"
                  className="rounded-md border border-gray-200 p-1.5 text-ink-muted transition-colors
                    enabled:hover:bg-gray-50 disabled:opacity-40"
                >
                  <ChevronLeft size={14} />
                </button>
                <span className="px-2 text-[11px] text-ink-muted tnum">
                  {data.page} / {data.totalPages}
                </span>
                <button
                  onClick={() => onPageChange(data.page + 1)}
                  disabled={data.page >= data.totalPages}
                  aria-label="Next page"
                  className="rounded-md border border-gray-200 p-1.5 text-ink-muted transition-colors
                    enabled:hover:bg-gray-50 disabled:opacity-40"
                >
                  <ChevronRight size={14} />
                </button>
              </div>
            </footer>
          )}
        </>
      )}
    </section>
  );
}
