import { useBrand } from "../lib/brand";
import TopicsEditor from "../components/TopicsEditor";
import CompetitorsEditor from "../components/CompetitorsEditor";
import CompanyProfileCard from "../components/CompanyProfileCard";
import { Settings } from "lucide-react";
import PageHeader from "../components/ui/PageHeader";

export default function BrandSettingsPage() {
  const { brand } = useBrand();

  if (!brand) {
    return (
      <div className="flex items-center justify-center py-20">
        <p className="text-sm text-ink-muted">No brand found. Complete setup first.</p>
      </div>
    );
  }

  return (
    <div>
      <PageHeader icon={Settings} title="Brand settings" subtitle={brand.name} />

      <div className="space-y-6">
        <section className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
          <h2 className="text-sm font-semibold text-ink mb-1">Brand profile</h2>
          <p className="text-xs text-ink-muted mb-4">Name, domain and logo editing is coming soon.</p>
          <dl className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-xs text-ink-muted">Name</dt>
              <dd className="text-ink">{brand.name}</dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Domain</dt>
              <dd className="text-ink">{brand.domain}</dd>
            </div>
          </dl>
        </section>

        <section className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
          <h2 className="text-sm font-semibold text-ink mb-1">Competitors</h2>
          <p className="text-xs text-ink-muted mb-4">
            Add, rename or remove the brands you're benchmarked against. Changes apply to future analysis runs.
          </p>
          <CompetitorsEditor key={brand.id} brandId={brand.id} />
        </section>

        <section className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
          <h2 className="text-sm font-semibold text-ink mb-4">Topics & prompts</h2>
          <TopicsEditor
            key={brand.id}
            brandId={brand.id}
            submitLabel="Save changes"
            savingLabel="Saving…"
          />
        </section>

        <section className="bg-surface rounded-card border border-gray-100 shadow-card p-6">
          <h2 className="text-sm font-semibold text-ink mb-1">Company profile</h2>
          <CompanyProfileCard key={brand.id} brandId={brand.id} />
        </section>
      </div>
    </div>
  );
}
