import { FormEvent, useEffect, useState } from "react";
import { apiGet, apiPost, ApiError } from "../lib/api";
import { SuggestedTopic, Topic, TopicsSavePayload } from "../lib/types";
import { ChevronDown, ChevronUp, RotateCcw, Sparkles, X } from "lucide-react";

// id is present for rows loaded from the server, absent for ones the user
// just added -- this is exactly what save_topics (BACKEND/app/services/__init__.py)
// uses to tell "update this row" from "create a new row" apart. Omitting a
// previously-present id from the save payload ARCHIVES that row server-side;
// it never deletes it, so PromptExecution history is never orphaned.
interface PromptEntry { id?: string; text: string }
interface TopicEntry { id?: string; name: string; prompts: PromptEntry[]; expanded: boolean }

interface TopicsEditorProps {
  brandId: string;
  onSaved?: (topics: Topic[]) => void;
  onBack?: () => void;
  backLabel?: string;
  submitLabel?: string;
  savingLabel?: string;
}

export default function TopicsEditor({
  brandId, onSaved, onBack,
  backLabel = "← Back", submitLabel = "Continue →", savingLabel = "Saving…",
}: TopicsEditorProps) {
  const [topics, setTopics] = useState<TopicEntry[]>([]);
  const [suggestLoading, setSuggestLoading] = useState(false);
  const [saveLoading, setSaveLoading] = useState(false);
  const [error, setError] = useState("");
  const [suggested, setSuggested] = useState(false);

  const [showArchived, setShowArchived] = useState(false);
  const [archivedTopics, setArchivedTopics] = useState<Topic[] | null>(null);
  const [archivedLoading, setArchivedLoading] = useState(false);

  useEffect(() => {
    if (!brandId) return;
    apiGet<Topic[]>(`/brands/${brandId}/topics`)
      .then((data) => {
        if (data.length > 0) {
          setTopics(data.map((t) => ({
            id: t.id,
            name: t.name,
            prompts: t.prompts.map((p) => ({ id: p.id, text: p.text })),
            expanded: true,
          })));
        }
      })
      .catch(() => {/* no-op */});
  }, [brandId]);

  const loadSuggestions = async () => {
    setSuggestLoading(true);
    setError("");
    try {
      const data = await apiPost<SuggestedTopic[]>(`/brands/${brandId}/topics/suggest`, {});
      setTopics((prev) => [
        ...prev,
        ...data.map((t) => ({
          name: t.name,
          prompts: t.prompts.map((p) => ({ text: p })),
          expanded: true,
        })),
      ]);
      setSuggested(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load suggestions.");
    } finally {
      setSuggestLoading(false);
    }
  };

  const toggleShowArchived = async () => {
    const next = !showArchived;
    setShowArchived(next);
    if (next && archivedTopics === null) {
      setArchivedLoading(true);
      try {
        const all = await apiGet<Topic[]>(`/brands/${brandId}/topics?includeArchived=true`);
        setArchivedTopics(all.filter((t) => t.status === "archived"));
      } catch {
        setArchivedTopics([]);
      } finally {
        setArchivedLoading(false);
      }
    }
  };

  const restoreTopic = (topic: Topic) => {
    setArchivedTopics((prev) => (prev ?? []).filter((t) => t.id !== topic.id));
    setTopics((prev) => [
      ...prev,
      {
        id: topic.id,
        name: topic.name,
        prompts: topic.prompts.map((p) => ({ id: p.id, text: p.text })),
        expanded: true,
      },
    ]);
  };

  const toggleExpand = (i: number) =>
    setTopics((prev) => prev.map((t, idx) => idx === i ? { ...t, expanded: !t.expanded } : t));

  const updateTopicName = (i: number, v: string) =>
    setTopics((prev) => prev.map((t, idx) => idx === i ? { ...t, name: v } : t));

  const updatePrompt = (ti: number, pi: number, v: string) =>
    setTopics((prev) => prev.map((t, idx) =>
      idx === ti ? { ...t, prompts: t.prompts.map((p, j) => j === pi ? { ...p, text: v } : p) } : t
    ));

  const removePrompt = (ti: number, pi: number) =>
    setTopics((prev) => prev.map((t, idx) =>
      idx === ti ? { ...t, prompts: t.prompts.filter((_, j) => j !== pi) } : t
    ));

  const addPrompt = (ti: number) =>
    setTopics((prev) => prev.map((t, idx) =>
      idx === ti ? { ...t, prompts: [...t.prompts, { text: "" }] } : t
    ));

  const removeTopic = (i: number) =>
    setTopics((prev) => prev.filter((_, idx) => idx !== i));

  const addTopic = () =>
    setTopics((prev) => [...prev, { name: "", prompts: [{ text: "" }], expanded: true }]);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    const payload: TopicsSavePayload = {
      topics: topics
        .filter((t) => t.name.trim())
        .map((t) => ({
          id: t.id,
          name: t.name.trim(),
          prompts: t.prompts
            .map((p) => ({ id: p.id, text: p.text.trim() }))
            .filter((p) => p.text.length >= 10),
        })),
    };
    if (payload.topics.length === 0) { setError("Add at least one topic."); return; }
    setSaveLoading(true);
    try {
      const saved = await apiPost<Topic[]>(`/brands/${brandId}/topics`, payload);
      onSaved?.(saved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save topics.");
    } finally {
      setSaveLoading(false);
    }
  };

  return (
    <>
      {error && (
        <p role="alert" className="mb-4 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">{error}</p>
      )}

      {!suggested && (
        <button
          type="button"
          onClick={loadSuggestions}
          disabled={suggestLoading}
          className="w-full mb-5 flex items-center justify-center gap-2 rounded-md border border-brand/40 bg-brand/5 text-brand py-2.5 text-sm font-medium hover:bg-brand/10 disabled:opacity-50 transition-colors"
        >
          <Sparkles size={14} />
          {suggestLoading ? "Generating suggestions…" : "Auto-suggest topics for me"}
        </button>
      )}

      <form onSubmit={save} noValidate>
        <div className="space-y-3 mb-5">
          {topics.map((topic, ti) => (
            <div key={topic.id ?? `new-${ti}`} className="rounded-card border border-gray-200 bg-surface">
              <div className="flex items-center gap-2 px-3 py-2.5">
                <input
                  type="text"
                  value={topic.name}
                  onChange={(e) => updateTopicName(ti, e.target.value)}
                  placeholder="Topic name"
                  className="flex-1 text-sm font-medium text-ink bg-transparent outline-none placeholder-ink-muted"
                />
                <button type="button" onClick={() => toggleExpand(ti)} className="text-ink-muted hover:text-ink" aria-label="Toggle">
                  {topic.expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                <button type="button" onClick={() => removeTopic(ti)} className="text-ink-muted hover:text-red-600 transition-colors" aria-label="Remove topic">
                  <X size={14} />
                </button>
              </div>

              {topic.expanded && (
                <div className="border-t border-gray-100 px-3 py-2 space-y-2">
                  {topic.prompts.map((prompt, pi) => (
                    <div key={prompt.id ?? `new-${pi}`} className="flex items-start gap-2">
                      <span className="mt-2 w-1.5 h-1.5 rounded-full bg-ink-muted/40 flex-shrink-0" />
                      <input
                        type="text"
                        value={prompt.text}
                        onChange={(e) => updatePrompt(ti, pi, e.target.value)}
                        placeholder="e.g. What are the best alternatives to Acme?"
                        className="flex-1 text-xs text-ink bg-transparent outline-none placeholder-ink-muted py-1.5"
                      />
                      <button type="button" onClick={() => removePrompt(ti, pi)} className="mt-1.5 text-ink-muted hover:text-red-600 transition-colors" aria-label="Remove prompt">
                        <X size={12} />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => addPrompt(ti)}
                    className="text-xs text-brand hover:underline"
                  >
                    + Add prompt
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        <button
          type="button"
          onClick={addTopic}
          className="w-full mb-3 rounded-md border border-dashed border-gray-300 text-ink-muted py-2 text-sm hover:border-brand hover:text-brand transition-colors"
        >
          + Add topic
        </button>

        <button
          type="button"
          onClick={toggleShowArchived}
          className="w-full mb-5 text-xs text-ink-muted hover:text-ink underline text-left"
        >
          {showArchived ? "Hide archived topics" : "Show archived topics"}
        </button>

        {showArchived && (
          <div className="space-y-2 mb-5">
            {archivedLoading && <p className="text-xs text-ink-muted">Loading archived topics…</p>}
            {!archivedLoading && archivedTopics?.length === 0 && (
              <p className="text-xs text-ink-muted">No archived topics.</p>
            )}
            {archivedTopics?.map((t) => (
              <div key={t.id} className="flex items-center justify-between rounded-card border border-gray-100 bg-gray-50 px-3 py-2.5 opacity-70">
                <div>
                  <p className="text-sm font-medium text-ink-muted">{t.name}</p>
                  <p className="text-[11px] text-ink-muted">{t.prompts.length} prompt(s) · archived</p>
                </div>
                <button
                  type="button"
                  onClick={() => restoreTopic(t)}
                  className="flex items-center gap-1 text-xs text-brand hover:underline"
                >
                  <RotateCcw size={12} /> Restore
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="flex gap-3">
          {onBack && (
            <button
              type="button"
              onClick={onBack}
              className="flex-1 rounded-md border border-gray-300 text-ink py-2.5 text-sm font-medium hover:bg-gray-50 transition-colors"
            >
              {backLabel}
            </button>
          )}
          <button
            type="submit"
            disabled={saveLoading}
            className="flex-1 rounded-md bg-brand text-white py-2.5 text-sm font-semibold hover:bg-brand-dark disabled:opacity-50 transition-colors"
          >
            {saveLoading ? savingLabel : submitLabel}
          </button>
        </div>
      </form>
    </>
  );
}
