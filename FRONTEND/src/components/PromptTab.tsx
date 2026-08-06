import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiDelete, apiPatch, apiGet, ApiError } from "../lib/api";
import { useBrand } from "../lib/brand";
import { PromptOverviewRow, PromptsOverview, PromptTopicGroup } from "../lib/types";
import { platformLabel } from "../lib/citationStyles";
import PromptDetailDrawer from "./PromptDetailDrawer";
import CreatePromptModal from "./CreatePromptModal";
import {
  AlertCircle, ChevronDown, ChevronRight, Minus, MoreHorizontal, Plus,
  RotateCcw, Search, TrendingDown, TrendingUp,
} from "lucide-react";

const COLLAPSED_KEY = "airpulse_collapsed_topics";

/** Which topics are collapsed, persisted so the accordion survives tab
 *  switches within a session (PRD § Accordion behaviour). Stores the collapsed
 *  set rather than the expanded one so newly-added topics default to open. */
function loadCollapsed(): Set<string> {
  try {
    const raw = sessionStorage.getItem(COLLAPSED_KEY);
    return new Set<string>(raw ? JSON.parse(raw) : []);
  } catch {
    return new Set();
  }
}

function TrendIcon({ trend }: { trend: PromptOverviewRow["trend"] }) {
  if (trend === "up") return <TrendingUp size={12} className="text-green-600" aria-label="Trending up" />;
  if (trend === "down") return <TrendingDown size={12} className="text-red-500" aria-label="Trending down" />;
  return <Minus size={12} className="text-ink-muted" aria-label="Stable" />;
}

function PromptRow({
  prompt, onOpen, onToggleStatus, onDelete,
}: {
  prompt: PromptOverviewRow;
  onOpen: () => void;
  onToggleStatus: () => void;
  onDelete: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menuOpen]);

  return (
    <tr className="border-t border-gray-50 hover:bg-gray-50/60">
      <td className="py-2 pl-10 pr-2">
        <button onClick={onOpen} className="block w-full text-left group">
          <span className="block truncate text-xs text-ink group-hover:text-brand group-hover:underline">
            {prompt.text}
          </span>
          {prompt.branded && (
            <span
              title="Names your brand, so the answer repeats it. Excluded from the AI Citation score."
              className="mt-0.5 inline-block rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700"
            >
              Branded
            </span>
          )}
        </button>
      </td>

      <td className="w-40 px-2 py-2">
        <div className="flex items-center justify-end gap-1.5">
          <span className="text-xs font-semibold text-ink tnum">{prompt.visibility}%</span>
          <TrendIcon trend={prompt.trend} />
          <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
            prompt.health === "bad" ? "bg-red-50 text-red-700" : "bg-green-50 text-green-700"
          }`}>
            {prompt.health === "bad" ? "Bad" : "Good"}
          </span>
        </div>
        {prompt.topEngine && (
          <span className="block text-right text-[10px] text-ink-muted">
            best: {platformLabel(prompt.topEngine)}
          </span>
        )}
      </td>

      <td className="w-20 px-2 py-2 text-right text-xs text-ink-muted tnum">{prompt.executions}</td>

      <td className="w-24 px-2 py-2 text-center">
        <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium capitalize ${
          prompt.status === "active" ? "bg-green-50 text-green-700" : "bg-gray-100 text-ink-muted"
        }`}>
          {prompt.status}
        </span>
      </td>

      <td className="w-10 px-2 py-2 text-right">
        <div ref={menuRef} className="relative inline-block">
          <button
            onClick={() => setMenuOpen((v) => !v)}
            aria-label={`Actions for prompt: ${prompt.text.slice(0, 40)}`}
            aria-expanded={menuOpen}
            className="rounded p-1 text-ink-muted transition-colors hover:bg-gray-100 hover:text-ink"
          >
            <MoreHorizontal size={14} />
          </button>
          {menuOpen && (
            <div role="menu" className="absolute right-0 z-30 mt-1 w-40 rounded-md border border-gray-200 bg-surface p-1 shadow-lg">
              <button role="menuitem" onClick={() => { setMenuOpen(false); onOpen(); }}
                      className="w-full rounded px-2 py-1.5 text-left text-xs text-ink hover:bg-gray-50">
                View details
              </button>
              <button role="menuitem" onClick={() => { setMenuOpen(false); onToggleStatus(); }}
                      className="w-full rounded px-2 py-1.5 text-left text-xs text-ink hover:bg-gray-50">
                {prompt.status === "active" ? "Pause tracking" : "Resume tracking"}
              </button>
              <button role="menuitem" onClick={() => { setMenuOpen(false); onDelete(); }}
                      className="w-full rounded px-2 py-1.5 text-left text-xs text-red-600 hover:bg-red-50">
                Delete
              </button>
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}

export default function PromptTab({ brandId, period }: { brandId: string; period: number }) {
  const [data, setData] = useState<PromptsOverview | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [topicFilter, setTopicFilter] = useState("all");
  const [collapsed, setCollapsed] = useState<Set<string>>(loadCollapsed);
  const [openPromptId, setOpenPromptId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const { brand } = useBrand();

  const load = useCallback(async () => {
    setError("");
    try {
      setData(await apiGet<PromptsOverview>(`/prompts/overview?brandId=${brandId}&period=${period}`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load prompts.");
    }
  }, [brandId, period]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    try { sessionStorage.setItem(COLLAPSED_KEY, JSON.stringify([...collapsed])); } catch { /* quota */ }
  }, [collapsed]);

  const toggleTopic = (id: string) =>
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });

  const setStatus = async (prompt: PromptOverviewRow) => {
    const status = prompt.status === "active" ? "paused" : "active";
    try {
      await apiPatch(`/prompts/${prompt.id}`, { status });
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update the prompt.");
    }
  };

  const remove = async (prompt: PromptOverviewRow) => {
    if (!window.confirm(`Delete this prompt? Its past results stay in reports.\n\n"${prompt.text}"`)) return;
    try {
      await apiDelete(`/prompts/${prompt.id}`);
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete the prompt.");
    }
  };

  // Search and topic filtering are client-side: the whole set is already
  // loaded, so a round trip per keystroke would only add latency.
  const visible: PromptTopicGroup[] = useMemo(() => {
    const groups = data?.topics ?? [];
    const q = search.trim().toLowerCase();
    return groups
      .filter((t) => topicFilter === "all" || t.id === topicFilter)
      .map((t) => ({ ...t, prompts: q ? t.prompts.filter((p) => p.text.toLowerCase().includes(q)) : t.prompts }))
      .filter((t) => t.prompts.length > 0 || !q);
  }, [data, search, topicFilter]);

  const totals = useMemo(() => {
    const groups = data?.topics ?? [];
    const prompts = groups.flatMap((t) => t.prompts);
    return {
      prompts: prompts.length,
      unbranded: prompts.filter((p) => !p.branded).length,
      executions: groups.reduce((sum, t) => sum + t.executions, 0),
    };
  }, [data]);

  if (!data) {
    return (
      <div className="space-y-3" aria-busy="true">
        {[64, 220, 180].map((h) => (
          <div key={h} className="animate-pulse rounded-card border border-gray-100 bg-surface shadow-card"
               style={{ height: h }} />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 rounded-card border border-gray-100 bg-surface px-3 py-2.5 shadow-card">
        <div className="relative">
          <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search prompts…"
            aria-label="Search prompts"
            className="w-52 rounded-md border border-gray-200 py-1.5 pl-7 pr-3 text-xs
              focus:outline-none focus:ring-2 focus:ring-brand/30"
          />
        </div>

        <label htmlFor="promptTopicFilter" className="sr-only">Filter by topic</label>
        <select
          id="promptTopicFilter"
          value={topicFilter}
          onChange={(e) => setTopicFilter(e.target.value)}
          className="rounded-md border border-gray-200 bg-surface px-2 py-1.5 text-xs text-ink
            focus:outline-none focus:ring-2 focus:ring-brand"
        >
          <option value="all">All topics</option>
          {data.topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>

        <button
          onClick={load}
          aria-label="Refresh prompt list"
          className="rounded-md border border-gray-200 p-1.5 text-ink-muted transition-colors hover:bg-gray-50 hover:text-ink"
        >
          <RotateCcw size={13} />
        </button>

        <span className="text-[11px] text-ink-muted tnum">
          {totals.prompts} prompts · {totals.unbranded} unbranded · {totals.executions} executions
        </span>

        <button
          onClick={() => setShowCreate(true)}
          disabled={data.topics.length === 0}
          className="ml-auto flex items-center gap-1.5 rounded-md bg-brand px-3 py-1.5 text-xs font-semibold
            text-white transition-colors hover:bg-brand-dark disabled:opacity-50"
        >
          <Plus size={13} /> Create prompt
        </button>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle size={15} /> {error}
        </div>
      )}

      {totals.unbranded === 0 && totals.prompts > 0 && (
        <div className="flex items-start gap-2 rounded-card border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <AlertCircle size={14} className="mt-0.5 shrink-0" />
          <span>
            Every prompt names your brand, so none of them can measure visibility —
            the <strong>AI Citation</strong> dimension (25% of your GEO score) stays unscored.
            Add category prompts like “best custom software companies in India”.
          </span>
        </div>
      )}

      {visible.length === 0 ? (
        <div className="rounded-card border border-gray-100 bg-surface p-10 text-center shadow-card">
          <p className="text-sm text-ink-muted">
            {search ? `No prompt matches “${search}”.` : "No prompts configured for this brand yet."}
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-card border border-gray-100 bg-surface shadow-card">
          <table className="w-full min-w-[680px] text-sm">
            <thead>
              <tr className="text-[11px] uppercase tracking-wide text-ink-muted">
                <th scope="col" className="py-2 pl-4 pr-2 text-left font-medium">Topics &amp; prompt</th>
                <th scope="col" className="w-40 px-2 py-2 text-right font-medium">Visibility</th>
                <th scope="col" className="w-20 px-2 py-2 text-right font-medium">Runs</th>
                <th scope="col" className="w-24 px-2 py-2 text-center font-medium">Status</th>
                <th scope="col" className="w-10" aria-label="Actions" />
              </tr>
            </thead>
            {visible.map((topic) => {
              const isCollapsed = collapsed.has(topic.id);
              return (
                <tbody key={topic.id} className="border-t border-gray-100">
                  <tr className="bg-gray-50/70">
                    <th scope="rowgroup" colSpan={1} className="py-2 pl-4 pr-2 text-left">
                      <button
                        onClick={() => toggleTopic(topic.id)}
                        aria-expanded={!isCollapsed}
                        className="flex items-center gap-1.5 text-xs font-semibold text-ink"
                      >
                        {isCollapsed ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
                        {topic.name}
                        <span className="font-normal text-ink-muted tnum">({topic.promptCount})</span>
                      </button>
                    </th>
                    <td className="px-2 py-2 text-right text-xs font-semibold text-ink tnum">{topic.visibility}%</td>
                    <td className="px-2 py-2 text-right text-xs text-ink-muted tnum">{topic.executions}</td>
                    <td colSpan={2} />
                  </tr>
                  {!isCollapsed && topic.prompts.map((p) => (
                    <PromptRow
                      key={p.id}
                      prompt={p}
                      onOpen={() => setOpenPromptId(p.id)}
                      onToggleStatus={() => setStatus(p)}
                      onDelete={() => remove(p)}
                    />
                  ))}
                </tbody>
              );
            })}
          </table>
        </div>
      )}

      {openPromptId && (
        <PromptDetailDrawer promptId={openPromptId} onClose={() => setOpenPromptId(null)} />
      )}

      {showCreate && (
        <CreatePromptModal
          topics={data.topics}
          defaultTopicId={topicFilter !== "all" ? topicFilter : undefined}
          brandName={brand?.name ?? ""}
          onClose={() => setShowCreate(false)}
          onCreated={load}
        />
      )}
    </div>
  );
}
