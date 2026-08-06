import { useCallback, useEffect, useMemo, useState } from "react";
import { apiGet, ApiError } from "../lib/api";
import {
  CitationCategories, CitationCategory, CitationFilterState, CitationList, CitationRank,
  CitationShare, DomainSort, MissedCoverage, TopCitationDomains, TopPromptMovers, Topic,
} from "../lib/types";
import CitationFilterBar, { EMPTY_FILTERS } from "./CitationFilterBar";
import CitationShareCard from "./CitationShareCard";
import CitationRankCard from "./CitationRankCard";
import CitationCategoryBar from "./CitationCategoryBar";
import CitationDomainsTable from "./CitationDomainsTable";
import { MissedCoveragePanel, TopPromptMoversPanel } from "./CitationOpportunities";
import CitationLinksList from "./CitationLinksList";
import PromptDetailDrawer from "./PromptDetailDrawer";
import { AlertCircle } from "lucide-react";

/** Serialises the filter state into the comma-separated params every citation
 *  endpoint accepts. An empty array is omitted entirely — the backend reads a
 *  missing param as "no filter". */
function filterParams(f: CitationFilterState): string {
  const parts: string[] = [];
  if (f.citationTypes.length) parts.push(`citationType=${f.citationTypes.join(",")}`);
  if (f.contentTypes.length) parts.push(`contentType=${f.contentTypes.join(",")}`);
  if (f.topics.length) parts.push(`topics=${f.topics.join(",")}`);
  if (f.platforms.length) parts.push(`platforms=${f.platforms.join(",")}`);
  return parts.length ? `&${parts.join("&")}` : "";
}

export default function CitationTab({
  brandId, period, periods, onPeriodChange,
}: {
  brandId: string;
  period: number;
  periods: { label: string; value: number }[];
  onPeriodChange: (value: number) => void;
}) {
  const [filters, setFilters] = useState<CitationFilterState>(EMPTY_FILTERS);
  const [topics, setTopics] = useState<Topic[]>([]);

  const [share, setShare] = useState<CitationShare | null>(null);
  const [rank, setRank] = useState<CitationRank | null>(null);
  const [categories, setCategories] = useState<CitationCategories | null>(null);
  const [movers, setMovers] = useState<TopPromptMovers | null>(null);
  const [missed, setMissed] = useState<MissedCoverage | null>(null);
  const [domains, setDomains] = useState<TopCitationDomains | null>(null);
  const [links, setLinks] = useState<CitationList | null>(null);
  const [error, setError] = useState("");

  const [sortBy, setSortBy] = useState<DomainSort>("recent");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [openPromptId, setOpenPromptId] = useState<string | null>(null);

  const params = useMemo(
    () => `brandId=${brandId}&period=${period}${filterParams(filters)}`,
    [brandId, period, filters],
  );

  // Topic list for the filter dropdown — loaded once per brand, not per filter
  // change, since the roster doesn't move while you're filtering.
  useEffect(() => {
    apiGet<Topic[]>(`/brands/${brandId}/topics`).then(setTopics).catch(() => {});
  }, [brandId]);

  // Any filter change invalidates pagination — page 4 of the old result set is
  // meaningless against the new one.
  useEffect(() => { setPage(1); }, [params, sortBy, search]);

  const loadSections = useCallback(async () => {
    setError("");
    try {
      const [s, r, c, m, mc, l] = await Promise.all([
        apiGet<CitationShare>(`/visibility/citation-share?${params}`),
        apiGet<CitationRank>(`/visibility/citation-rank?${params}`),
        apiGet<CitationCategories>(`/visibility/citation-categories?${params}`),
        apiGet<TopPromptMovers>(`/visibility/top-prompt-movers?${params}`),
        apiGet<MissedCoverage>(`/visibility/missed-coverage?${params}`),
        apiGet<CitationList>(`/visibility/citation?${params}`),
      ]);
      setShare(s); setRank(r); setCategories(c); setMovers(m); setMissed(mc); setLinks(l);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load citation data.");
    }
  }, [params]);

  useEffect(() => { loadSections(); }, [loadSections]);

  // The table refetches on its own controls too, so it gets its own effect
  // rather than re-running the other five sections on every keystroke.
  useEffect(() => {
    const q = `${params}&sortBy=${sortBy}&page=${page}${search ? `&search=${encodeURIComponent(search)}` : ""}`;
    const timer = setTimeout(() => {
      apiGet<TopCitationDomains>(`/visibility/top-citation-domains?${q}`).then(setDomains).catch(() => {});
    }, search ? 250 : 0);
    return () => clearTimeout(timer);
  }, [params, sortBy, page, search]);

  const categoryCounts = useMemo(
    () => Object.fromEntries((categories?.categories ?? []).map((c) => [c.category, c.count])),
    [categories],
  );

  return (
    <div className="space-y-6">
      <CitationFilterBar
        filters={filters}
        onChange={setFilters}
        topics={topics}
        period={period}
        periods={periods}
        onPeriodChange={onPeriodChange}
        categoryCounts={categoryCounts}
      />

      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle size={15} /> {error}
        </div>
      )}

      {!share || !rank || !categories || !movers || !missed ? (
        <div className="space-y-6" aria-busy="true">
          {[320, 180, 280].map((h) => (
            <div key={h} className="animate-pulse rounded-card border border-gray-100 bg-surface shadow-card"
                 style={{ height: h }} />
          ))}
        </div>
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-2 items-start">
            <CitationShareCard data={share} />
            <CitationRankCard data={rank} />
          </div>

          <CitationCategoryBar
            data={categories}
            selected={filters.citationTypes}
            onChange={(citationTypes: CitationCategory[]) => setFilters({ ...filters, citationTypes })}
          />

          <div className="grid gap-6 lg:grid-cols-2 items-start">
            <TopPromptMoversPanel data={movers} onOpenPrompt={setOpenPromptId} />
            <MissedCoveragePanel data={missed} />
          </div>

          {domains && (
            <CitationDomainsTable
              data={domains}
              sortBy={sortBy}
              search={search}
              onSortChange={setSortBy}
              onSearchChange={setSearch}
              onPageChange={setPage}
            />
          )}

          {links && <CitationLinksList rows={links.rows} />}
        </>
      )}

      {openPromptId && (
        <PromptDetailDrawer promptId={openPromptId} onClose={() => setOpenPromptId(null)} />
      )}
    </div>
  );
}
