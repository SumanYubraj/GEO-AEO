import { FormEvent, useEffect, useState } from "react";
import { apiDelete, apiGet, apiPatch, apiPost, ApiError } from "../lib/api";
import { Brand } from "../lib/types";
import { Check, Pencil, Plus, Trash2, X } from "lucide-react";

interface CompetitorsEditorProps {
  brandId: string;
}

// Editing goes through PATCH /brands/:id/competitors/:competitorId rather than
// delete-then-re-add: the competitor Brand row (and therefore its tracking
// history) is preserved when you only meant to fix a typo in the name.
export default function CompetitorsEditor({ brandId }: CompetitorsEditorProps) {
  const [competitors, setCompetitors] = useState<Brand[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [adding, setAdding] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editDomain, setEditDomain] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    apiGet<Brand[]>(`/brands/${brandId}/competitors`)
      .then((data) => { if (!cancelled) setCompetitors(data); })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : "Could not load competitors.");
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [brandId]);

  const addCompetitor = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!name.trim() || !domain.trim()) { setError("Name and domain are required."); return; }
    setAdding(true);
    try {
      const comp = await apiPost<Brand>(`/brands/${brandId}/competitors`, {
        name: name.trim(),
        domain: domain.trim(),
      });
      // Re-adding a previously removed competitor returns the same row, so
      // replace rather than append to avoid a duplicate in the list.
      setCompetitors((prev) => [...prev.filter((c) => c.id !== comp.id), comp]);
      setName("");
      setDomain("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add competitor.");
    } finally {
      setAdding(false);
    }
  };

  const startEdit = (comp: Brand) => {
    setError("");
    setEditingId(comp.id);
    setEditName(comp.name);
    setEditDomain(comp.domain);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditName("");
    setEditDomain("");
  };

  const saveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingId) return;
    setError("");
    if (!editName.trim() || !editDomain.trim()) { setError("Name and domain are required."); return; }
    setSavingEdit(true);
    try {
      const updated = await apiPatch<Brand>(`/brands/${brandId}/competitors/${editingId}`, {
        name: editName.trim(),
        domain: editDomain.trim(),
      });
      setCompetitors((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      cancelEdit();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save changes.");
    } finally {
      setSavingEdit(false);
    }
  };

  const removeCompetitor = async (comp: Brand) => {
    if (!window.confirm(`Stop tracking ${comp.name}? Past results stay, future runs skip it.`)) return;
    setError("");
    try {
      await apiDelete(`/brands/${brandId}/competitors/${comp.id}`);
      setCompetitors((prev) => prev.filter((c) => c.id !== comp.id));
      if (editingId === comp.id) cancelEdit();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove competitor.");
    }
  };

  return (
    <div>
      {error && (
        <p role="alert" className="mb-3 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-xs text-ink-muted">Loading competitors…</p>
      ) : competitors.length === 0 ? (
        <p className="mb-4 text-xs text-ink-muted">No competitors tracked yet — add your first one below.</p>
      ) : (
        <ul className="mb-4 space-y-2">
          {competitors.map((c) => (
            <li key={c.id} className="rounded-md border border-gray-200 bg-surface px-3 py-2">
              {editingId === c.id ? (
                <form onSubmit={saveEdit} noValidate className="flex items-center gap-2">
                  <input
                    type="text"
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    aria-label="Competitor name"
                    className="input-field flex-1"
                  />
                  <input
                    type="text"
                    value={editDomain}
                    onChange={(e) => setEditDomain(e.target.value)}
                    aria-label="Competitor domain"
                    className="input-field flex-1"
                  />
                  <button
                    type="submit"
                    disabled={savingEdit}
                    className="text-ink-muted hover:text-brand disabled:opacity-50 transition-colors"
                    aria-label="Save changes"
                  >
                    <Check size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={cancelEdit}
                    className="text-ink-muted hover:text-ink transition-colors"
                    aria-label="Cancel editing"
                  >
                    <X size={16} />
                  </button>
                </form>
              ) : (
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-ink">{c.name}</p>
                    <p className="text-xs text-ink-muted">{c.domain}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <button
                      onClick={() => startEdit(c)}
                      className="text-ink-muted hover:text-brand transition-colors"
                      aria-label={`Edit ${c.name}`}
                    >
                      <Pencil size={14} />
                    </button>
                    <button
                      onClick={() => removeCompetitor(c)}
                      className="text-ink-muted hover:text-red-600 transition-colors"
                      aria-label={`Remove ${c.name}`}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={addCompetitor} noValidate className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="newCompName" className="block text-xs font-medium text-ink mb-1">Name</label>
            <input
              id="newCompName"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Rival Co."
              className="input-field"
            />
          </div>
          <div>
            <label htmlFor="newCompDomain" className="block text-xs font-medium text-ink mb-1">Domain</label>
            <input
              id="newCompDomain"
              type="text"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="rival.com"
              className="input-field"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={adding}
          className="flex w-full items-center justify-center gap-1.5 rounded-md border border-brand text-brand py-2 text-sm font-medium hover:bg-brand hover:text-white disabled:opacity-50 transition-colors"
        >
          <Plus size={14} />
          {adding ? "Adding…" : "Add competitor"}
        </button>
      </form>
    </div>
  );
}
