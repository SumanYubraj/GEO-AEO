import { CitationCategory } from "./types";

/** Single source of truth for citation-category colour + label.
 *  Previously each of CitationDomainsTable / CitationTab / CitationFilterBar
 *  kept its own copy, so they drifted (different labels, different palettes). */
export const CATEGORY_BADGE: Record<string, string> = {
  owned: "bg-brand/10 text-brand",
  competitor: "bg-red-50 text-red-600",
  earned: "bg-green-50 text-green-700",
  social: "bg-purple-50 text-purple-700",
};

export const CATEGORY_LABEL: Record<CitationCategory, string> = {
  owned: "Owned",
  competitor: "Competitor",
  earned: "Earned",
  social: "Social",
};

export const badgeClass = (category: string) =>
  CATEGORY_BADGE[category] ?? "bg-gray-100 text-ink-muted";

/** Platform chips. Every tracked engine now returns citations (web search is on
 *  for all three), so the platform is meaningful signal rather than always
 *  "perplexity". */
export const PLATFORM_LABEL: Record<string, string> = {
  openai: "ChatGPT",
  gemini: "Gemini",
  perplexity: "Perplexity",
  google_ai: "Google AI",
};

export const platformLabel = (p: string) => PLATFORM_LABEL[p] ?? p;

/** "example.com/blog/post" -> "/blog/post", and "" for a bare domain, so the
 *  list can show the actual page cited instead of repeating the domain. */
export function urlPath(url: string): string {
  try {
    const { pathname, search } = new URL(url);
    const path = pathname === "/" ? "" : pathname;
    return path + (search || "");
  } catch {
    return "";
  }
}

export function relativeDay(iso: string): string {
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return "";
  const days = Math.floor((Date.now() - then.getTime()) / 86_400_000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return `${days}d ago`;
  return then.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}
