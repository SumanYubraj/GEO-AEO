import { useCallback, useEffect, useState } from "react";
import { apiDelete, apiGet, ApiError } from "../lib/api";
import {
  Brand, CompetitorsOverview, SentimentSummary, ShareOfVoice,
  TrendGroupBy, VisibilityMetric, VisibilityTrends,
} from "../lib/types";
import CompetitorMatrix from "./CompetitorMatrix";
import ShareOfVoiceChart from "./ShareOfVoiceChart";
import VisibilityTrendChart from "./VisibilityTrendChart";
import AddCompetitorModal from "./AddCompetitorModal";
import { AlertCircle } from "lucide-react";

// Stacked in the PRD's order: Competitor Matrix → Share of Voice → Visibility
// Trends.
export default function CompetitorsTab({ brandId, period }: { brandId: string; period: number }) {
  const [overview, setOverview] = useState<CompetitorsOverview | null>(null);
  const [sov, setSov] = useState<ShareOfVoice | null>(null);
  const [trends, setTrends] = useState<VisibilityTrends | null>(null);
  const [sentiment, setSentiment] = useState<SentimentSummary | null>(null);
  const [error, setError] = useState("");
  const [showAdd, setShowAdd] = useState(false);

  const [metric, setMetric] = useState<VisibilityMetric>("visibility");
  const [groupBy, setGroupBy] = useState<TrendGroupBy>("competitors");
  const [trendMetric, setTrendMetric] = useState<VisibilityMetric>("visibility");
  // Bumped after add/delete so every card refetches against the new roster.
  const [refreshKey, setRefreshKey] = useState(0);

  const query = `brandId=${brandId}&period=${period}`;

  const load = useCallback(async () => {
    setError("");
    try {
      const [o, s, t, sent] = await Promise.all([
        apiGet<CompetitorsOverview>(`/visibility/competitors?${query}&metric=${metric}`),
        apiGet<ShareOfVoice>(`/visibility/share-of-voice?${query}`),
        apiGet<VisibilityTrends>(`/visibility/trends?${query}&groupBy=${groupBy}&metric=${trendMetric}`),
        apiGet<SentimentSummary>(`/visibility/sentiment?${query}`),
      ]);
      setOverview(o); setSov(s); setTrends(t); setSentiment(sent);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load competitor data.");
    }
  }, [query, metric, groupBy, trendMetric]);

  useEffect(() => { load(); }, [load, refreshKey]);

  const handleAdded = (competitor: Brand) => {
    // The new row's numbers only exist after the next analysis run, but it
    // should appear in the matrix immediately -- so refetch rather than
    // splicing a fabricated all-zero row into state.
    void competitor;
    setRefreshKey((k) => k + 1);
  };

  const handleDelete = async (brandName: string) => {
    const row = overview?.rows.find((r) => r.brand === brandName);
    if (!row) return;
    // Optimistic: drop the row now, reconcile with the server after.
    setOverview((prev) => prev && { ...prev, rows: prev.rows.filter((r) => r.brand !== brandName) });
    try {
      const competitors = await apiGet<Brand[]>(`/brands/${brandId}/competitors`);
      const match = competitors.find((c) => c.name === brandName || c.domain === row.domain);
      if (match) await apiDelete(`/brands/${brandId}/competitors/${match.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove competitor.");
    } finally {
      setRefreshKey((k) => k + 1);
    }
  };

  if (!overview || !sov || !trends) {
    return (
      <div className="space-y-6" aria-busy="true">
        {[220, 260, 320].map((h) => (
          <div key={h} className="bg-surface rounded-card border border-gray-100 shadow-card animate-pulse"
               style={{ height: h }} />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div role="alert" className="flex items-center gap-2 bg-red-50 border border-red-200 rounded-card px-4 py-3 text-sm text-red-700">
          <AlertCircle size={15} /> {error}
        </div>
      )}

      <CompetitorMatrix
        data={overview}
        metric={metric}
        onMetricChange={setMetric}
        onAddCompetitor={() => setShowAdd(true)}
        onDeleteCompetitor={handleDelete}
      />

      <ShareOfVoiceChart data={sov} />

      <VisibilityTrendChart
        trends={trends}
        sentiment={sentiment}
        groupBy={groupBy}
        metric={trendMetric}
        onGroupByChange={setGroupBy}
        onMetricChange={setTrendMetric}
      />

      {showAdd && (
        <AddCompetitorModal
          brandId={brandId}
          onClose={() => setShowAdd(false)}
          onAdded={handleAdded}
        />
      )}
    </div>
  );
}
