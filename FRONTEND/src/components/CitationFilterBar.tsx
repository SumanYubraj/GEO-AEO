import { CitationCategory, CitationFilterState, CitedContentType, Topic } from "../lib/types";
import { CATEGORY_LABEL, PLATFORM_LABEL } from "../lib/citationStyles";
import MultiSelectDropdown from "./ui/MultiSelectDropdown";
import { RotateCcw } from "lucide-react";

const CITATION_TYPES: CitationCategory[] = ["earned", "social", "owned", "competitor"];

// The parser's real vocabulary. The PRD lists "Documentation" as a separate
// content type, but nothing produces it — showing a filter that can only ever
// return nothing is worse than omitting it.
const CONTENT_TYPES: { value: CitedContentType; label: string }[] = [
  { value: "website", label: "Website" },
  { value: "blog", label: "Blog" },
  { value: "news", label: "News" },
  { value: "document", label: "Document" },
  { value: "video", label: "Video" },
  { value: "social_post", label: "Social post" },
];

const PLATFORMS = ["openai", "gemini", "perplexity"];

export const EMPTY_FILTERS: CitationFilterState = {
  citationTypes: [], contentTypes: [], topics: [], platforms: [],
};

export const filterCount = (f: CitationFilterState) =>
  f.citationTypes.length + f.contentTypes.length + f.topics.length + f.platforms.length;

export default function CitationFilterBar({
  filters, onChange, topics, period, periods, onPeriodChange, categoryCounts,
}: {
  filters: CitationFilterState;
  onChange: (f: CitationFilterState) => void;
  topics: Topic[];
  period: number;
  periods: { label: string; value: number }[];
  onPeriodChange: (value: number) => void;
  categoryCounts: Record<string, number>;
}) {
  const set = <K extends keyof CitationFilterState>(key: K, value: CitationFilterState[K]) =>
    onChange({ ...filters, [key]: value });

  const active = filterCount(filters);

  return (
    // Sticky so the controls stay reachable while scrolling the seven sections
    // they govern. top-0 sits under the app shell's own header.
    <div className="sticky top-0 z-30 -mx-1 mb-2 rounded-card border border-gray-100 bg-surface/95
      px-3 py-2.5 shadow-card backdrop-blur supports-[backdrop-filter]:bg-surface/80">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1.5">
          <label htmlFor="citationPeriod" className="text-[11px] text-ink-muted">Date range</label>
          <select
            id="citationPeriod"
            value={period}
            onChange={(e) => onPeriodChange(Number(e.target.value))}
            className="rounded-md border border-gray-200 bg-surface px-2 py-1.5 text-xs text-ink
              focus:outline-none focus:ring-2 focus:ring-brand"
          >
            {periods.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
          </select>
        </div>

        <MultiSelectDropdown
          label="Citation type"
          options={CITATION_TYPES.map((c) => ({
            value: c, label: CATEGORY_LABEL[c], count: categoryCounts[c],
          }))}
          selected={filters.citationTypes}
          onChange={(v) => set("citationTypes", v as CitationCategory[])}
        />

        <MultiSelectDropdown
          label="Content type"
          options={CONTENT_TYPES}
          selected={filters.contentTypes}
          onChange={(v) => set("contentTypes", v as CitedContentType[])}
        />

        <MultiSelectDropdown
          label="Topics"
          searchable
          options={topics.map((t) => ({ value: t.id, label: t.name }))}
          selected={filters.topics}
          onChange={(v) => set("topics", v)}
        />

        <MultiSelectDropdown
          label="Platforms"
          options={PLATFORMS.map((p) => ({ value: p, label: PLATFORM_LABEL[p] ?? p }))}
          selected={filters.platforms}
          onChange={(v) => set("platforms", v)}
        />

        <span className="text-[11px] text-ink-muted" title="Daily buckets are the only granularity in v1.">
          Daily · vs. previous period
        </span>

        {active > 0 && (
          <button
            onClick={() => onChange(EMPTY_FILTERS)}
            className="ml-auto flex items-center gap-1 rounded-md px-2 py-1.5 text-[11px]
              text-brand hover:bg-brand/5 transition-colors"
          >
            <RotateCcw size={11} /> Clear {active} filter{active === 1 ? "" : "s"}
          </button>
        )}
      </div>
    </div>
  );
}
