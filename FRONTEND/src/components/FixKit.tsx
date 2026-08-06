import { useState } from "react";
import { Copy, Check, Code2, Files, AlertTriangle } from "lucide-react";
import { AuditReport, FixArtifact, DuplicateCluster } from "../lib/types";

// ── copy-to-clipboard button ─────────────────────────────────────────────────

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {/* no-op */}
      }}
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium
        border border-gray-200 text-ink-muted hover:text-ink hover:bg-gray-50 transition-colors"
    >
      {copied ? <Check size={12} className="text-green-600" /> : <Copy size={12} />}
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

// ── one artifact (collapsible code block) ─────────────────────────────────────

function ArtifactCard({ a }: { a: FixArtifact }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-gray-100 rounded-card bg-surface overflow-hidden">
      <div className="px-4 py-3 flex items-start gap-3">
        <Code2 size={15} className="text-brand mt-0.5 shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <p className="text-sm font-semibold text-ink">{a.title}</p>
            <span className="text-[10px] uppercase tracking-wide bg-gray-100 text-ink-muted px-1.5 py-0.5 rounded font-mono">
              {a.language}
            </span>
          </div>
          <p className="text-xs text-amber-700 mt-1">{a.reason}</p>
          <p className="text-xs text-ink-muted mt-1 leading-relaxed">{a.description}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <CopyButton text={a.content} />
          <button
            onClick={() => setOpen(v => !v)}
            className="text-xs text-brand font-medium hover:underline"
          >
            {open ? "Hide" : "View"}
          </button>
        </div>
      </div>
      {open && (
        <pre className="text-[11px] leading-relaxed bg-slate-900 text-slate-100 px-4 py-3 overflow-x-auto font-mono">
          {a.content}
        </pre>
      )}
    </div>
  );
}

// ── a near-duplicate cluster ──────────────────────────────────────────────────

function DuplicateRow({ c }: { c: DuplicateCluster }) {
  return (
    <div className="border border-amber-200 bg-amber-50/40 rounded-card px-4 py-3">
      <div className="flex items-center gap-2 mb-2">
        <AlertTriangle size={13} className="text-amber-600" />
        <p className="text-sm font-medium text-ink">
          {c.pages.length} pages are {c.similarity}% identical
        </p>
      </div>
      <ul className="space-y-1 pl-5">
        {c.pages.map(p => (
          <li key={p.pageId} className="text-xs text-ink-muted truncate">
            <span className="text-ink">{p.title}</span> — {p.url}
          </li>
        ))}
      </ul>
    </div>
  );
}

// ── main ──────────────────────────────────────────────────────────────────────

export default function FixKit({ report }: { report: AuditReport }) {
  return (
    <div className="space-y-6">
      {/* Duplicate content */}
      <div className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
        <div className="flex items-center gap-2 mb-1">
          <Files size={16} className="text-amber-500" />
          <h3 className="text-sm font-semibold text-ink">Duplicate content</h3>
          <span className="text-xs text-ink-muted tnum">({report.duplicates.length})</span>
        </div>
        <p className="text-xs text-ink-muted mb-4">
          When pages are near-identical, AI engines can't tell which to cite — authority gets split.
        </p>
        {report.duplicates.length === 0 ? (
          <p className="text-sm text-ink-muted">No near-duplicate pages found. 👍</p>
        ) : (
          <div className="space-y-2">
            {report.duplicates.map((c, i) => <DuplicateRow key={i} c={c} />)}
          </div>
        )}
      </div>

      {/* Generated fix artifacts */}
      <div className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
        <div className="flex items-center gap-2 mb-1">
          <Code2 size={16} className="text-brand" />
          <h3 className="text-sm font-semibold text-ink">Generated fix artifacts</h3>
          <span className="text-xs text-ink-muted tnum">({report.artifacts.length})</span>
        </div>
        <p className="text-xs text-ink-muted mb-4">
          Ready-to-paste code tailored to the gaps we found. Replace any <code>&lt;placeholders&gt;</code> with your real values.
        </p>
        <div className="space-y-3">
          {report.artifacts.map(a => <ArtifactCard key={a.id} a={a} />)}
        </div>
      </div>
    </div>
  );
}
