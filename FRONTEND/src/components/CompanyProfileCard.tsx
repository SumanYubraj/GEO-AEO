import { useEffect, useState } from "react";
import { apiGet, apiPost, ApiError } from "../lib/api";
import { CompanyProfile } from "../lib/types";
import { AlertTriangle, RefreshCw, Sparkles } from "lucide-react";

// Read-only by design: this profile grounds the citation judge (verifying
// whether a name-match is a genuine, on-topic mention) -- it never writes to
// or feeds the Topics & Prompts editor, which stays entirely user-authored.
export default function CompanyProfileCard({ brandId }: { brandId: string }) {
  const [profile, setProfile] = useState<CompanyProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [building, setBuilding] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      setProfile(await apiGet<CompanyProfile>(`/brands/${brandId}/profile`));
    } catch (err) {
      // 404 just means "not generated yet" -- not an error state.
      if (err instanceof ApiError && err.status !== 404) {
        setError(err.message);
      }
      setProfile(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [brandId]); // eslint-disable-line react-hooks/exhaustive-deps

  const build = async () => {
    setError("");
    setBuilding(true);
    try {
      setProfile(await apiPost<CompanyProfile>(`/brands/${brandId}/profile/build`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate the profile.");
    } finally {
      setBuilding(false);
    }
  };

  return (
    <div>
      <p className="text-xs text-ink-muted mb-4">
        A short summary of what your company does, read from your own website. Used only to help
        the citation checker tell a genuine mention of you apart from an unrelated namesake — it
        never changes your tracked prompts above.
      </p>

      {error && (
        <p role="alert" className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          {error}
        </p>
      )}

      {loading ? (
        <div className="h-20 animate-pulse rounded-md bg-gray-50" />
      ) : !profile ? (
        <div className="rounded-md border border-dashed border-gray-200 bg-gray-50/60 px-4 py-6 text-center">
          <p className="mb-3 text-xs text-ink-muted">No profile generated yet.</p>
          <button
            onClick={build}
            disabled={building}
            className="inline-flex items-center gap-1.5 rounded-md bg-brand px-3 py-1.5 text-xs font-semibold
              text-white transition-colors hover:bg-brand-dark disabled:opacity-50"
          >
            <Sparkles size={13} />
            {building ? "Reading your site…" : "Generate profile"}
          </button>
        </div>
      ) : (
        <div className="rounded-md border border-gray-200 bg-canvas p-4">
          {profile.isFallback && (
            <p className="mb-2 flex items-start gap-1.5 text-[11px] text-amber-700">
              <AlertTriangle size={12} className="mt-0.5 shrink-0" />
              Your site couldn't be read (blocked, unreachable, or too thin), so this is a
              placeholder based on the name and domain only. Try regenerating once it's reachable.
            </p>
          )}
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">{profile.summary}</p>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-gray-200 pt-3">
            <p className="text-[11px] text-ink-muted">
              {profile.sourceUrls.length > 0 ? (
                <>Read from {profile.sourceUrls.length} page{profile.sourceUrls.length === 1 ? "" : "s"} ·{" "}
                  {new Date(profile.generatedAt).toLocaleDateString()}</>
              ) : (
                <>Generated {new Date(profile.generatedAt).toLocaleDateString()}</>
              )}
            </p>
            <button
              onClick={build}
              disabled={building}
              className="flex items-center gap-1.5 text-[11px] font-medium text-brand hover:underline disabled:opacity-50"
            >
              <RefreshCw size={11} className={building ? "animate-spin" : ""} />
              {building ? "Regenerating…" : "Regenerate"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
