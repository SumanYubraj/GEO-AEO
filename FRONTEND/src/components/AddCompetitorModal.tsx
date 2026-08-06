import { FormEvent, useEffect, useRef, useState } from "react";
import { apiPost, ApiError } from "../lib/api";
import { Brand } from "../lib/types";
import { X } from "lucide-react";

export default function AddCompetitorModal({
  brandId, onClose, onAdded,
}: {
  brandId: string;
  onClose: () => void;
  onAdded: (competitor: Brand) => void;
}) {
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const firstFieldRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    firstFieldRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!name.trim() || !domain.trim()) { setError("Name and domain are required."); return; }
    setSaving(true);
    try {
      const competitor = await apiPost<Brand>(`/brands/${brandId}/competitors`, {
        name: name.trim(), domain: domain.trim(),
      });
      onAdded(competitor);
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add competitor.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="addCompetitorTitle"
        className="w-full max-w-md rounded-card bg-surface shadow-xl border border-gray-100 p-6"
      >
        <div className="flex items-start justify-between mb-1">
          <h2 id="addCompetitorTitle" className="text-sm font-semibold text-ink">Add competitor</h2>
          <button onClick={onClose} aria-label="Close" className="text-ink-muted hover:text-ink transition-colors">
            <X size={16} />
          </button>
        </div>
        <p className="text-xs text-ink-muted mb-4">
          Tracked from the next analysis run onwards. Past answers are not re-scanned.
        </p>

        {error && (
          <p role="alert" className="mb-3 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
            {error}
          </p>
        )}

        <form onSubmit={submit} noValidate className="space-y-3">
          <div>
            <label htmlFor="acName" className="block text-xs font-medium text-ink mb-1">Name</label>
            <input
              ref={firstFieldRef} id="acName" type="text" value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Accenture" className="input-field"
            />
          </div>
          <div>
            <label htmlFor="acDomain" className="block text-xs font-medium text-ink mb-1">Domain</label>
            <input
              id="acDomain" type="text" value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="accenture.com" className="input-field"
            />
          </div>
          <div className="flex gap-3 pt-1">
            <button
              type="button" onClick={onClose}
              className="flex-1 rounded-md border border-gray-300 text-ink py-2 text-sm font-medium hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit" disabled={saving}
              className="flex-1 rounded-md bg-brand text-white py-2 text-sm font-semibold hover:bg-brand-dark disabled:opacity-50 transition-colors"
            >
              {saving ? "Adding…" : "Add competitor"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
