import { CitationCategories, CitationCategory } from "../lib/types";
import { CATEGORY_LABEL } from "../lib/citationStyles";

// PRD § Citation Categories colours.
const CATEGORY_FILL: Record<CitationCategory, string> = {
  earned: "#0088FE",
  social: "#0E7490",
  owned: "#166534",
  competitor: "#991B1B",
};

export default function CitationCategoryBar({
  data, selected, onChange,
}: {
  data: CitationCategories;
  selected: CitationCategory[];
  onChange: (values: CitationCategory[]) => void;
}) {
  const shown = data.categories.filter((c) => c.count > 0);
  const total = shown.reduce((sum, c) => sum + c.count, 0);

  const toggle = (category: CitationCategory) =>
    onChange(selected.includes(category)
      ? selected.filter((c) => c !== category)
      : [...selected, category]);

  return (
    <section className="bg-surface rounded-card border border-gray-100 shadow-card p-5">
      <h3 className="text-sm font-semibold text-ink mb-1">Citation categories</h3>
      <p className="text-xs text-ink-muted mb-4">
        Where your citations come from. Click a category to filter every section on this tab.
      </p>

      {total === 0 ? (
        <p className="py-6 text-center text-xs text-ink-muted">No citations in this period.</p>
      ) : (
        <>
          <div
            className="flex h-6 w-full overflow-hidden rounded-md"
            role="img"
            aria-label={shown.map((c) => `${CATEGORY_LABEL[c.category]} ${c.percent}%`).join(", ")}
          >
            {shown.map((c) => (
              <div
                key={c.category}
                title={`${CATEGORY_LABEL[c.category]}: ${c.percent}% (${c.count})`}
                style={{ width: `${(c.count / total) * 100}%`, backgroundColor: CATEGORY_FILL[c.category] }}
                className="flex items-center justify-center text-[10px] font-semibold text-white tnum"
              >
                {c.percent >= 8 && `${Math.round(c.percent)}%`}
              </div>
            ))}
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {data.categories.map((c) => {
              const on = selected.includes(c.category);
              const disabled = c.count === 0;
              return (
                <label
                  key={c.category}
                  className={`flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs transition-colors
                    ${disabled ? "border-gray-100 text-ink-muted/50 cursor-not-allowed"
                      : on ? "border-brand/40 bg-brand/5 cursor-pointer"
                      : "border-gray-200 hover:bg-gray-50 cursor-pointer"}`}
                >
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={disabled}
                    onChange={() => toggle(c.category)}
                    className="accent-[#0A74E0]"
                  />
                  <span
                    className="h-2.5 w-2.5 rounded-sm"
                    style={{ backgroundColor: CATEGORY_FILL[c.category] }}
                    aria-hidden
                  />
                  <span className="text-ink">{CATEGORY_LABEL[c.category]}</span>
                  <span className="text-ink-muted tnum">{c.percent}% ({c.count})</span>
                </label>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
