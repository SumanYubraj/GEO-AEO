import { useEffect, useState } from "react";
import { apiGet, ApiError } from "../lib/api";
import { AuthorityTier, BrandAuthorityDetail } from "../lib/types";
import { platformLabel } from "../lib/citationStyles";
import { barColor, scoreColor, sevDot, sevStyle } from "../lib/colors";
import Favicon from "./ui/Favicon";
import {
  AlertCircle, ChevronDown, ChevronRight, ExternalLink, FileText, Info, Link2, ShieldCheck,
} from "lucide-react";

function TierSection({ tier }: { tier: AuthorityTier }) {
  const [open, setOpen] = useState(tier.domainCount > 0 && tier.weight >= 20);
  const pct = tier.weight > 0 ? (tier.points / tier.weight) * 100 : 0;

  return (
    <div className="border-t border-gray-50 first:border-t-0">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 py-3 text-left transition-colors hover:bg-gray-50/60"
        disabled={tier.domainCount === 0}
      >
        {tier.domainCount > 0
          ? (open ? <ChevronDown size={13} className="shrink-0 text-ink-muted" /> : <ChevronRight size={13} className="shrink-0 text-ink-muted" />)
          : <span className="w-[13px] shrink-0" />}
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="text-sm font-medium text-ink">{tier.label}</span>
            <span className="text-[10px] text-ink-muted tnum">max {tier.weight} pts</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-gray-100">
            <div className="h-full rounded-full bg-brand" style={{ width: `${pct}%` }} />
          </div>
        </div>
        <span className="w-16 shrink-0 text-right text-xs text-ink-muted tnum">
          {tier.domainCount} source{tier.domainCount === 1 ? "" : "s"}
        </span>
        <span className="w-14 shrink-0 text-right text-sm font-bold text-ink tnum">
          {tier.points.toFixed(1)}
        </span>
      </button>

      {open && tier.domains.length > 0 && (
        <ul className="space-y-1 pb-3 pl-7">
          {tier.domains.map((d) => (
            <li key={d.domain} className="flex flex-wrap items-center gap-2 text-xs">
              <Favicon domain={d.domain} size={12} />
              <a href={d.urls[0]} target="_blank" rel="noreferrer" className="text-ink hover:underline">
                {d.domain}
              </a>
              {d.unbranded && (
                <span title="Found via a question that named no brand — the engine volunteered it"
                      className="rounded bg-green-50 px-1.5 py-0.5 text-[10px] font-medium text-green-700">
                  unprompted
                </span>
              )}
              <span
                title={d.verifiedBy === "text"
                  ? "We read the page and confirmed it names your brand"
                  : "The site blocked our fetch, but the URL is a brand profile page"}
                className="flex items-center gap-0.5 rounded bg-gray-100 px-1.5 py-0.5 text-[10px] text-ink-muted"
              >
                {d.verifiedBy === "text" ? <FileText size={9} /> : <Link2 size={9} />}
                {d.verifiedBy === "text" ? "page verified" : "URL match"}
              </span>
              <span className="text-[10px] text-ink-muted">
                {d.platforms.map(platformLabel).join(", ")}
              </span>
              {d.urls.length > 1 && (
                <span className="text-[10px] text-ink-muted tnum">· {d.urls.length} pages</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function BrandAuthorityTab({ brandId }: { brandId: string }) {
  const [data, setData] = useState<BrandAuthorityDetail | null>(null);
  const [error, setError] = useState("");
  const [showRejected, setShowRejected] = useState(false);

  useEffect(() => {
    setData(null);
    setError("");
    apiGet<BrandAuthorityDetail>(`/visibility/brand-authority?brandId=${brandId}`)
      .then(setData)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load Brand Authority."));
  }, [brandId]);

  if (error) {
    return (
      <div role="alert" className="flex items-center gap-2 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        <AlertCircle size={15} /> {error}
      </div>
    );
  }
  if (!data) {
    return (
      <div className="space-y-6" aria-busy="true">
        {[140, 260].map((h) => (
          <div key={h} className="animate-pulse rounded-card border border-gray-100 bg-surface shadow-card" style={{ height: h }} />
        ))}
      </div>
    );
  }

  if (data.status === "pending" || data.score === null) {
    return (
      <div className="space-y-6">
        <section className="rounded-card border border-gray-100 bg-surface p-8 text-center shadow-card">
          <ShieldCheck size={28} className="mx-auto mb-3 text-ink-muted" />
          <h3 className="mb-1 text-sm font-semibold text-ink">Not measured yet</h3>
          <p className="mx-auto max-w-md text-sm text-ink-muted">
            Brand Authority needs a completed run for {data.domain}. Start one from the GEO Audit tab.
          </p>
        </section>
        <CompetitorTable rows={data.competitors} />
      </div>
    );
  }

  const ev = data.evidence;

  return (
    <div className="space-y-6">
      <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
        <div className="flex flex-wrap items-start gap-5">
          <div className="text-center">
            <div className={`text-4xl font-bold leading-none tnum ${scoreColor(data.score)}`}>{data.score}</div>
            <div className="mt-1 text-[11px] text-ink-muted">out of 100</div>
          </div>
          <div className="min-w-[240px] flex-1">
            <h3 className="text-sm font-semibold text-ink">Brand Authority</h3>
            <p className="mt-0.5 text-xs text-ink-muted">{ev?.proxySummary ?? data.summary}</p>
            {data.providerLabel && (
              <span className="mt-1.5 inline-block rounded bg-gray-100 px-1.5 py-0.5 text-[10px] font-medium text-ink-muted">
                Source: {data.providerLabel}
              </span>
            )}
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-gray-100">
              <div className={`h-full rounded-full ${barColor(data.score)}`} style={{ width: `${data.score}%` }} />
            </div>
          </div>
        </div>

        {ev && (
          <p className="mt-4 flex items-start gap-1.5 rounded-md bg-canvas px-3 py-2 text-[11px] leading-relaxed text-ink-muted">
            <Info size={12} className="mt-0.5 shrink-0" />
            <span>
              Measured from the sources AI engines cited about you — {ev.verifiedDomainCount} of {ev.citedUrlCount} cited
              pages were verified to actually name your brand. This is a sample of what AI search surfaces, not a
              full backlink audit, so treat it as directional.
            </span>
          </p>
        )}
      </section>

      {ev && (
        <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <h3 className="mb-1 text-sm font-semibold text-ink">How the score is built</h3>
          <p className="mb-3 text-xs text-ink-muted">
            Each source type has its own ceiling and diminishing returns, so no single kind of listing can max the score.
          </p>
          <div>
            {ev.tiers.map((t) => <TierSection key={t.key} tier={t} />)}
          </div>

          {ev.rejected.length > 0 && (
            <div className="mt-4 border-t border-gray-100 pt-3">
              <button
                onClick={() => setShowRejected((v) => !v)}
                className="text-[11px] font-medium text-brand hover:underline"
              >
                {showRejected ? "Hide" : "Show"} {ev.rejected.length} cited page
                {ev.rejected.length === 1 ? "" : "s"} that did not count
              </button>
              {showRejected && (
                <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto pr-1">
                  {ev.rejected.map((r, i) => (
                    <li key={`${r.url}-${i}`} className="flex items-center gap-2 text-[11px]">
                      <Favicon domain={r.domain} size={11} />
                      <a href={r.url} target="_blank" rel="noreferrer"
                         className="min-w-0 flex-1 truncate text-ink-muted hover:underline">
                        {r.domain}
                      </a>
                      <span className="shrink-0 text-ink-muted/70">{r.reason}</span>
                      <ExternalLink size={9} className="shrink-0 text-ink-muted/50" />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>
      )}

      {data.findings.length > 0 && (
        <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
          <h3 className="mb-4 text-sm font-semibold text-ink">Findings</h3>
          <div className="space-y-2">
            {data.findings.map((f, i) => (
              <div key={i} className={`rounded-lg border px-3 py-2.5 ${sevStyle[f.severity] ?? "border-slate-200 bg-slate-50"}`}>
                <div className="flex items-center gap-2">
                  <span className={`h-2 w-2 shrink-0 rounded-full ${sevDot[f.severity] ?? "bg-slate-400"}`} />
                  <p className="text-sm font-medium text-ink">{f.title}</p>
                </div>
                <p className="mt-1 pl-4 text-xs leading-relaxed text-ink-muted">{f.detail}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <CompetitorTable rows={data.competitors} yourComparable={ev?.comparableScore} />
    </div>
  );
}

function CompetitorTable({ rows, yourComparable }: {
  rows: BrandAuthorityDetail["competitors"];
  yourComparable?: number;
}) {
  const scored = rows.filter((r) => r.score !== null);
  const max = Math.max(...scored.map((r) => r.score ?? 0), 1);

  return (
    <section className="rounded-card border border-gray-100 bg-surface p-6 shadow-card">
      <h3 className="mb-1 text-sm font-semibold text-ink">Category-question comparison</h3>
      <p className="mb-3 text-xs text-ink-muted">
        Everyone measured on the same footing: only sources found via prompts that name no brand.
      </p>
      {yourComparable !== undefined && (
        <p className="mb-4 flex items-start gap-1.5 rounded-md bg-amber-50 px-3 py-2 text-[11px] leading-relaxed text-amber-800">
          <Info size={12} className="mt-0.5 shrink-0" />
          <span>
            Your row here is lower than the score above on purpose. The headline counts every source we found,
            including ones surfaced by questions that named you. Competitors never get asked about by name, so
            for a fair comparison this table ignores those — showing who has third-party backing when buyers
            ask <em>category</em> questions.
          </span>
        </p>
      )}
      {scored.length === 0 ? (
        <p className="py-4 text-center text-xs text-ink-muted">
          No scores yet — these refresh on the next GEO Audit run.
        </p>
      ) : (
        <div className="space-y-2">
          {rows.map((r) => (
            <div key={r.domain} className="flex items-center gap-3 py-1">
              <div className="flex w-44 shrink-0 items-center gap-1.5">
                <Favicon domain={r.domain} />
                <span className={`truncate text-sm ${r.isOwner ? "font-semibold text-ink" : "text-ink-muted"}`}>
                  {r.name}{r.isOwner && " (You)"}
                </span>
              </div>
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100">
                {r.score !== null && (
                  <div
                    className={`h-full rounded-full ${r.isOwner ? "bg-brand" : "bg-slate-400"}`}
                    style={{ width: `${(r.score / max) * 100}%` }}
                  />
                )}
              </div>
              <span className="w-10 shrink-0 text-right text-sm font-bold tnum text-ink">{r.score ?? "—"}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
