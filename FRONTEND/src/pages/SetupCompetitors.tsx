import { FormEvent, useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { apiPost, apiDelete } from "../lib/api";
import { Brand } from "../lib/types";
import SetupShell from "../components/SetupShell";
import { ApiError } from "../lib/api";
import { X } from "lucide-react";

interface Competitor {
  id: string;
  name: string;
  domain: string;
}

export default function SetupCompetitors() {
  const navigate = useNavigate();
  const location = useLocation();
  const brandId: string = (location.state as { brandId: string } | null)?.brandId ?? "";

  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [added, setAdded] = useState<Competitor[]>([]);
  const [addError, setAddError] = useState("");
  const [addLoading, setAddLoading] = useState(false);

  if (!brandId) {
    return (
      <SetupShell step={2} title="Competitors" subtitle="">
        <p className="text-sm text-red-600">Brand not found — please go back and create your brand first.</p>
        <button onClick={() => navigate("/setup/brand")} className="mt-4 text-xs text-brand underline">
          ← Back to brand setup
        </button>
      </SetupShell>
    );
  }

  const addCompetitor = async (e: FormEvent) => {
    e.preventDefault();
    setAddError("");
    if (!name.trim() || !domain.trim()) { setAddError("Name and domain are required."); return; }
    setAddLoading(true);
    try {
      const comp = await apiPost<Brand>(`/brands/${brandId}/competitors`, {
        name: name.trim(),
        domain: domain.trim(),
      });
      setAdded((prev) => [...prev, { id: comp.id, name: comp.name, domain: comp.domain }]);
      setName("");
      setDomain("");
    } catch (err) {
      setAddError(err instanceof ApiError ? err.message : "Could not add competitor.");
    } finally {
      setAddLoading(false);
    }
  };

  const removeCompetitor = async (comp: Competitor) => {
    try {
      await apiDelete(`/brands/${brandId}/competitors/${comp.id}`);
    } catch {
      /* best-effort */
    }
    setAdded((prev) => prev.filter((c) => c.id !== comp.id));
  };

  return (
    <SetupShell
      step={2}
      title="Competitors"
      subtitle="Add the brands you compete with. You can skip this and add them later."
    >
      {/* Added list */}
      {added.length > 0 && (
        <ul className="mb-5 space-y-2">
          {added.map((c) => (
            <li key={c.id} className="flex items-center justify-between rounded-md border border-gray-200 bg-surface px-3 py-2">
              <div>
                <p className="text-sm font-medium text-ink">{c.name}</p>
                <p className="text-xs text-ink-muted">{c.domain}</p>
              </div>
              <button
                onClick={() => removeCompetitor(c)}
                className="text-ink-muted hover:text-red-600 transition-colors"
                aria-label={`Remove ${c.name}`}
              >
                <X size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}

      {/* Add form */}
      {addError && (
        <p role="alert" className="mb-3 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
          {addError}
        </p>
      )}
      <form onSubmit={addCompetitor} noValidate className="space-y-3 mb-6">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="cName" className="block text-xs font-medium text-ink mb-1">Name</label>
            <input
              id="cName"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Rival Co."
              className="input-field"
            />
          </div>
          <div>
            <label htmlFor="cDomain" className="block text-xs font-medium text-ink mb-1">Domain</label>
            <input
              id="cDomain"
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
          disabled={addLoading}
          className="w-full rounded-md border border-brand text-brand py-2 text-sm font-medium hover:bg-brand hover:text-white disabled:opacity-50 transition-colors"
        >
          {addLoading ? "Adding…" : "+ Add competitor"}
        </button>
      </form>

      {/* Navigation */}
      <div className="flex gap-3">
        <button
          onClick={() => navigate("/setup/brand")}
          className="flex-1 rounded-md border border-gray-300 text-ink py-2.5 text-sm font-medium hover:bg-gray-50 transition-colors"
        >
          ← Back
        </button>
        <button
          onClick={() => navigate("/setup/topics", { state: { brandId } })}
          className="flex-1 rounded-md bg-brand text-white py-2.5 text-sm font-semibold hover:bg-brand-dark transition-colors"
        >
          Continue →
        </button>
      </div>
      {added.length === 0 && (
        <p className="mt-2 text-center text-xs text-ink-muted">No competitors yet — you can skip for now.</p>
      )}
    </SetupShell>
  );
}
