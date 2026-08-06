import { FormEvent, useEffect, useRef, useState } from "react";
import { apiPost, ApiError } from "../lib/api";
import { PromptTopicGroup } from "../lib/types";
import { PLATFORM_LABEL } from "../lib/citationStyles";
import { Info, X } from "lucide-react";

const MIN = 10;
const MAX = 500;

// Every configured engine runs every active prompt (see the orchestrator's
// prompt x platform fan-out), so per-prompt platform selection isn't wired to
// anything server-side. Shown read-only rather than as a control that silently
// does nothing.
const PLATFORMS = ["openai", "gemini", "perplexity"];

export default function CreatePromptModal({
  topics, defaultTopicId, brandName, onClose, onCreated,
}: {
  topics: PromptTopicGroup[];
  defaultTopicId?: string;
  brandName: string;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [text, setText] = useState("");
  const [topicId, setTopicId] = useState(defaultTopicId ?? topics[0]?.id ?? "");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const firstRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    firstRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const trimmed = text.trim();
  const tooShort = trimmed.length > 0 && trimmed.length < MIN;
  // Naming the brand makes the answer repeat it, so the prompt can't measure
  // visibility and gets excluded from the AI Citation score. Warn at write
  // time, not after a wasted run.
  const branded = brandName
    ? new RegExp(`(?<!\\w)${brandName.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w)`, "i").test(trimmed)
    : false;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (trimmed.length < MIN) { setError(`Prompt text must be at least ${MIN} characters.`); return; }
    if (!topicId) { setError("Pick a topic."); return; }
    setSaving(true);
    try {
      await apiPost(`/prompts`, { topicId, text: trimmed });
      onCreated();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the prompt.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div role="dialog" aria-modal="true" aria-labelledby="createPromptTitle"
           className="w-full max-w-lg rounded-card border border-gray-100 bg-surface p-6 shadow-xl">
        <div className="mb-4 flex items-start justify-between">
          <h2 id="createPromptTitle" className="text-sm font-semibold text-ink">Create prompt</h2>
          <button onClick={onClose} aria-label="Close" className="text-ink-muted transition-colors hover:text-ink">
            <X size={16} />
          </button>
        </div>

        {error && (
          <p role="alert" className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </p>
        )}

        <form onSubmit={submit} noValidate className="space-y-4">
          <div>
            <label htmlFor="promptText" className="mb-1 block text-xs font-medium text-ink">
              Prompt text <span className="text-red-600">*</span>
            </label>
            <textarea
              ref={firstRef}
              id="promptText"
              value={text}
              onChange={(e) => setText(e.target.value.slice(0, MAX))}
              rows={3}
              placeholder="e.g. What are the best custom software development companies in India?"
              aria-describedby="promptTextHelp"
              className="w-full resize-y rounded-md border border-gray-200 px-3 py-2 text-sm
                focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
            <div id="promptTextHelp" className="mt-1 flex items-center justify-between">
              <span className={`text-[11px] ${tooShort ? "text-red-600" : "text-ink-muted"}`}>
                {tooShort ? `At least ${MIN} characters` : `${MIN}–${MAX} characters`}
              </span>
              <span className="text-[11px] text-ink-muted tnum">{trimmed.length}/{MAX}</span>
            </div>
          </div>

          {branded && (
            <p className="flex items-start gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
              <Info size={12} className="mt-0.5 shrink-0" />
              <span>
                This prompt names <strong>{brandName}</strong>, so the answer will repeat it by construction.
                It still tracks positioning and sentiment, but it is <strong>excluded from the AI Citation score</strong>.
              </span>
            </p>
          )}

          <div>
            <label htmlFor="promptTopic" className="mb-1 block text-xs font-medium text-ink">Topic</label>
            <select
              id="promptTopic"
              value={topicId}
              onChange={(e) => setTopicId(e.target.value)}
              className="w-full rounded-md border border-gray-200 bg-surface px-3 py-2 text-sm
                focus:outline-none focus:ring-2 focus:ring-brand/30"
            >
              {topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>

          <div>
            <span className="mb-1 block text-xs font-medium text-ink">AI platforms</span>
            <div className="flex flex-wrap gap-1.5">
              {PLATFORMS.map((p) => (
                <span key={p} className="rounded-md bg-brand/5 px-2 py-1 text-[11px] font-medium text-brand">
                  {PLATFORM_LABEL[p] ?? p}
                </span>
              ))}
            </div>
            <p className="mt-1 text-[11px] text-ink-muted">
              Every active prompt runs on all configured engines.
            </p>
          </div>

          <div className="flex gap-3 pt-1">
            <button type="button" onClick={onClose}
                    className="flex-1 rounded-md border border-gray-300 py-2 text-sm font-medium text-ink transition-colors hover:bg-gray-50">
              Cancel
            </button>
            <button type="submit" disabled={saving || trimmed.length < MIN}
                    className="flex-1 rounded-md bg-brand py-2 text-sm font-semibold text-white transition-colors hover:bg-brand-dark disabled:opacity-50">
              {saving ? "Creating…" : "Create prompt"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
