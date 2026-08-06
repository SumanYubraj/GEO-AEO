import { ReactNode } from "react";

const STEPS = ["Brand", "Competitors", "Topics", "First run"];

interface Props {
  step: 1 | 2 | 3 | 4;
  title: string;
  subtitle: string;
  children: ReactNode;
}

export default function SetupShell({ step, title, subtitle, children }: Props) {
  return (
    <div className="min-h-screen bg-canvas flex flex-col items-center justify-start pt-12 px-4 pb-16">
      {/* Wordmark */}
      <div className="mb-8 text-center">
        <span className="text-xl font-bold text-brand tracking-tight">Auriga GEO</span>
      </div>

      {/* Step indicator */}
      <nav aria-label="Setup steps" className="flex items-center gap-0 mb-8">
        {STEPS.map((label, i) => {
          const n = i + 1;
          const active = n === step;
          const done = n < step;
          return (
            <div key={label} className="flex items-center">
              <div className="flex flex-col items-center">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold transition-colors
                    ${done ? "bg-brand text-white" : active ? "bg-brand text-white ring-2 ring-brand/30" : "bg-gray-200 text-ink-muted"}`}
                >
                  {done ? "✓" : n}
                </div>
                <span className={`mt-1 text-[10px] font-medium ${active ? "text-brand" : "text-ink-muted"}`}>{label}</span>
              </div>
              {i < STEPS.length - 1 && (
                <div className={`w-10 h-px mb-4 mx-1 ${done ? "bg-brand" : "bg-gray-200"}`} />
              )}
            </div>
          );
        })}
      </nav>

      {/* Card */}
      <div className="w-full max-w-md bg-surface rounded-card shadow-card p-8">
        <h1 className="text-lg font-semibold text-ink mb-1">{title}</h1>
        {subtitle && <p className="text-sm text-ink-muted mb-6">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
