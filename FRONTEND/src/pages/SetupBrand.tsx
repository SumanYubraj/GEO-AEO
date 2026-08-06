import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiPost } from "../lib/api";
import { Brand } from "../lib/types";
import { useAuth } from "../lib/auth";
import { useBrand } from "../lib/brand";
import SetupShell from "../components/SetupShell";
import { ApiError } from "../lib/api";

export default function SetupBrand() {
  const { refreshMe } = useAuth();
  const { setBrandId } = useBrand();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!name.trim()) { setError("Brand name is required."); return; }
    if (!domain.trim()) { setError("Domain is required."); return; }
    setLoading(true);
    try {
      const brand = await apiPost<Brand>("/brands", {
        name: name.trim(),
        domain: domain.trim(),
        logoUrl: logoUrl.trim() || null,
      });
      await refreshMe();
      setBrandId(brand.id);
      navigate("/setup/competitors", { state: { brandId: brand.id } });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <SetupShell step={1} title="Your brand" subtitle="Tell us about the brand you want to monitor.">
      {error && (
        <p role="alert" className="mb-4 rounded-md bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        <div>
          <label htmlFor="brandName" className="block text-xs font-medium text-ink mb-1">
            Brand name <span className="text-red-500">*</span>
          </label>
          <input
            id="brandName"
            type="text"
            autoFocus
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Acme"
            className="input-field"
          />
        </div>

        <div>
          <label htmlFor="domain" className="block text-xs font-medium text-ink mb-1">
            Website domain <span className="text-red-500">*</span>
          </label>
          <input
            id="domain"
            type="text"
            required
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            placeholder="e.g. acme.com or https://acme.com"
            className="input-field"
          />
          <p className="mt-1 text-xs text-ink-muted">We'll strip https:// and www. automatically.</p>
        </div>

        <div>
          <label htmlFor="logoUrl" className="block text-xs font-medium text-ink mb-1">
            Logo URL <span className="text-ink-muted font-normal">(optional)</span>
          </label>
          <input
            id="logoUrl"
            type="url"
            value={logoUrl}
            onChange={(e) => setLogoUrl(e.target.value)}
            placeholder="https://acme.com/logo.png"
            className="input-field"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-brand text-white py-2.5 text-sm font-semibold hover:bg-brand-dark focus:outline-none focus:ring-2 focus:ring-brand focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2"
        >
          {loading ? "Saving…" : "Continue →"}
        </button>
      </form>
    </SetupShell>
  );
}
