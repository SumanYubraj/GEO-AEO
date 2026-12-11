import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bot, BarChart3, Search, Zap, Globe, ShieldCheck, ArrowRight, ChevronDown,
  Sparkles, Check,
} from "lucide-react";
import AurigaLogo from "../components/ui/AurigaLogo";

/* ─── Intersection-observer hook for scroll-reveal ─── */
function useReveal() {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new IntersectionObserver(
      ([e]) => { if (e.isIntersecting) { setVisible(true); obs.disconnect(); } },
      { threshold: 0.15 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  return { ref, visible };
}

/* ─── AI engines the platform queries ─── */
const ENGINES = [
  { name: "ChatGPT", color: "#10a37f" },
  { name: "Gemini", color: "#4285f4" },
  { name: "Perplexity", color: "#6c47ff" },
  { name: "Google AI Overviews", color: "#ea4335" },
];

/* ─── Feature cards ─── */
const FEATURES = [
  {
    Icon: Bot,
    title: "AI Visibility Analysis",
    desc: "See exactly where and how your brand appears inside ChatGPT, Gemini, Perplexity and Google AI Overviews.",
  },
  {
    Icon: ShieldCheck,
    title: "GEO Audit",
    desc: "Crawl your site, score AI readiness across six dimensions, and surface the content gaps that keep you out of answers.",
  },
  {
    Icon: Search,
    title: "Competitor Benchmarking",
    desc: "Track how rivals rank in AI responses and find the topics where you can move ahead of them.",
  },
  {
    Icon: BarChart3,
    title: "Citations and Sources",
    desc: "See which pages the engines cite, so you know what content is earning you a mention and what is not.",
  },
  {
    Icon: Globe,
    title: "Topic Intelligence",
    desc: "Query topics tuned to your industry, so you track the conversations your buyers are actually having.",
  },
  {
    Icon: Zap,
    title: "Fast First Run",
    desc: "Add a brand, map a few competitors and topics, and get your first visibility report in minutes.",
  },
];

/* ─── How it works ─── */
const HOW = [
  { n: "01", title: "Add your brand", body: "Enter your brand name and domain. We read your site to understand what you do." },
  { n: "02", title: "Map competitors and topics", body: "Tell us who you compete with and which query topics matter most." },
  { n: "03", title: "Run the analysis", body: "We query every major AI engine and crawl your site in a single run." },
  { n: "04", title: "Act on the findings", body: "Work through prioritised recommendations to earn more AI mentions." },
];

/* ══════════════════════════════════════════════════════════════
   LANDING PAGE
══════════════════════════════════════════════════════════════ */
export default function LandingPage() {
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="min-h-screen bg-canvas text-ink font-sans antialiased overflow-x-hidden">

      {/* ── Navbar ── */}
      <header
        className={`fixed top-0 inset-x-0 z-50 transition-all duration-300 ${
          scrolled ? "bg-white/85 backdrop-blur-md border-b border-gray-100" : "bg-transparent"
        }`}
      >
        <div className="max-w-6xl mx-auto px-6 flex items-center justify-between h-16">
          <AurigaLogo height={24} />
          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-ink-muted">
            <a href="#features" className="hover:text-ink transition-colors">Features</a>
            <a href="#how" className="hover:text-ink transition-colors">How it works</a>
            <a href="#preview" className="hover:text-ink transition-colors">Preview</a>
          </nav>
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate("/login")}
              className="text-sm font-medium text-ink-muted hover:text-ink transition-colors"
            >
              Sign in
            </button>
            <button
              onClick={() => navigate("/login")}
              className="px-4 py-2 rounded-lg bg-brand text-white text-sm font-semibold hover:bg-brand-dark transition-colors"
            >
              Get started
            </button>
          </div>
        </div>
      </header>

      {/* ── Hero ── */}
      <section className="relative min-h-screen flex flex-col items-center justify-center text-center px-6 pt-24 pb-20 overflow-hidden">
        {/* Soft gradient orbs */}
        <div className="absolute top-[-6rem] left-1/2 -translate-x-1/2 w-[760px] h-[480px] bg-brand-mark/10 rounded-full blur-3xl pointer-events-none animate-pulse-slow" />
        <div className="absolute bottom-10 right-4 w-64 h-64 bg-accent/10 rounded-full blur-3xl pointer-events-none animate-pulse-slow" style={{ animationDelay: "1s" }} />
        <div className="absolute top-1/3 left-6 w-52 h-52 bg-brand/5 rounded-full blur-3xl pointer-events-none" />

        {/* Badge */}
        <div className="animate-fade-in-down mb-6 inline-flex items-center gap-2 rounded-full border border-brand/15 bg-white/70 px-4 py-1.5 text-xs font-semibold text-brand uppercase tracking-widest shadow-card">
          <Sparkles size={12} /> AI Search Visibility, by Auriga
        </div>

        {/* Headline */}
        <h1 className="animate-fade-in-up max-w-3xl text-4xl sm:text-5xl md:text-6xl font-extrabold text-ink leading-[1.08] tracking-tight">
          Own your brand in{" "}
          <span className="text-brand-mark relative whitespace-nowrap">
            every AI answer
            <span className="absolute -bottom-1 left-0 right-0 h-1 bg-brand-mark/25 rounded-full" />
          </span>
        </h1>

        <p className="animate-fade-in-up animation-delay-200 mt-6 max-w-xl text-base sm:text-lg text-ink-muted leading-relaxed">
          Auriga GEO monitors and optimises how ChatGPT, Gemini, Perplexity and Google AI
          Overviews mention your brand, so you show up where your buyers are searching.
        </p>

        {/* CTA buttons */}
        <div className="animate-fade-in-up animation-delay-300 mt-10 flex flex-wrap items-center justify-center gap-3">
          <button
            onClick={() => navigate("/login")}
            className="group flex items-center gap-2 px-7 py-3.5 rounded-xl bg-brand text-white font-semibold text-sm hover:bg-brand-dark transition-all shadow-lift hover:-translate-y-0.5"
          >
            Start for free
            <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
          </button>
          <a
            href="#preview"
            className="flex items-center gap-2 px-7 py-3.5 rounded-xl border border-gray-200 bg-white/70 text-ink text-sm font-semibold hover:border-brand/40 hover:bg-brand-tint transition-all"
          >
            See it in action
          </a>
        </div>

        {/* Engine chips */}
        <div className="animate-fade-in animation-delay-500 mt-14 flex flex-wrap justify-center gap-2.5">
          {ENGINES.map(({ name, color }, i) => (
            <div
              key={name}
              className="flex items-center gap-2 rounded-full border border-gray-200 bg-white px-4 py-1.5 text-xs font-medium shadow-card animate-float"
              style={{ animationDelay: `${i * 0.3}s` }}
            >
              <span className="h-2 w-2 rounded-full" style={{ background: color }} />
              {name}
            </div>
          ))}
        </div>

        {/* Scroll cue */}
        <a href="#features" className="absolute bottom-8 left-1/2 -translate-x-1/2 text-ink-muted/70 animate-bounce-slow">
          <ChevronDown size={24} />
        </a>
      </section>

      {/* ── Coverage strip (replaces the old stats band) ── */}
      <section className="bg-white border-y border-gray-100 py-10 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <p className="text-sm font-medium text-ink-muted">
            One analysis queries every major answer engine
          </p>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-x-10 gap-y-4">
            {ENGINES.map(({ name, color }) => (
              <div key={name} className="flex items-center gap-2 text-ink font-semibold text-sm">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
                {name}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Features ── */}
      <section id="features" className="py-24 px-6">
        <div className="max-w-6xl mx-auto">
          <SectionLabel>Platform</SectionLabel>
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center tracking-tight">
            Everything you need to win in AI search
          </h2>
          <p className="mt-4 text-center text-ink-muted max-w-xl mx-auto">
            A complete GEO and AEO toolkit, from real time AI visibility monitoring to deep site audits.
          </p>

          <div className="mt-16 grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {FEATURES.map(({ Icon, title, desc }, i) => (
              <RevealCard key={title} delay={i * 70}>
                <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-brand-tint text-brand">
                  <Icon size={20} />
                </div>
                <h3 className="text-base font-semibold text-ink mb-2">{title}</h3>
                <p className="text-sm text-ink-muted leading-relaxed">{desc}</p>
              </RevealCard>
            ))}
          </div>
        </div>
      </section>

      {/* ── How it works ── */}
      <section id="how" className="bg-white py-24 px-6 border-y border-gray-100">
        <div className="max-w-4xl mx-auto">
          <SectionLabel>How it works</SectionLabel>
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center tracking-tight">
            From setup to insight in minutes
          </h2>

          <div className="mt-16 grid sm:grid-cols-2 gap-5">
            {HOW.map(({ n, title, body }, i) => (
              <RevealCard key={n} delay={i * 90} className="flex gap-4">
                <span className="text-3xl font-extrabold text-brand/20 leading-none select-none">{n}</span>
                <div>
                  <h3 className="text-base font-semibold text-ink mb-1">{title}</h3>
                  <p className="text-sm text-ink-muted leading-relaxed">{body}</p>
                </div>
              </RevealCard>
            ))}
          </div>
        </div>
      </section>

      {/* ── Product preview ── */}
      <section id="preview" className="py-24 px-6">
        <div className="max-w-5xl mx-auto">
          <SectionLabel>Inside the dashboard</SectionLabel>
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center tracking-tight">
            Your AI visibility, at a glance
          </h2>
          <p className="mt-4 text-center text-ink-muted max-w-xl mx-auto">
            Share of voice, mention sentiment and the sources behind every answer, in one dense view.
          </p>
          <div className="mt-14">
            <DashboardPreview />
          </div>
        </div>
      </section>

      {/* ── Built by Auriga ── */}
      <section className="bg-white py-20 px-6 border-y border-gray-100">
        <div className="max-w-4xl mx-auto grid md:grid-cols-[auto,1fr] items-center gap-10">
          <AurigaLogo height={40} geo={false} className="justify-self-start md:justify-self-center" />
          <div>
            <h2 className="text-2xl font-bold text-ink tracking-tight">Built and run by Auriga IT</h2>
            <p className="mt-3 text-ink-muted leading-relaxed">
              Auriga GEO is an in house product from Auriga IT Consulting, a Jaipur based technology
              company and Frappe Official Partner delivering ERP, AI and data engagements since 2010.
              We built this to answer one question for our own brands and our clients: when buyers ask
              an AI assistant, does your name come up?
            </p>
            <ul className="mt-5 grid sm:grid-cols-2 gap-x-6 gap-y-2 text-sm text-ink">
              {[
                "Covers ChatGPT, Gemini, Perplexity and AI Overviews",
                "Site crawl plus AI readiness scoring",
                "Competitor and topic tracking",
                "Source and citation breakdown",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check size={16} className="text-brand mt-0.5 flex-shrink-0" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* ── CTA ── */}
      <section className="py-24 px-6">
        <div className="max-w-4xl mx-auto rounded-card bg-brand-tint border border-brand/10 px-8 py-16 text-center relative overflow-hidden">
          <div className="absolute top-[-4rem] right-[-3rem] w-72 h-72 bg-brand-mark/10 rounded-full blur-3xl pointer-events-none" />
          <div className="relative">
            <h2 className="text-3xl sm:text-4xl font-bold text-ink mb-4 tracking-tight">
              See how AI talks about your brand
            </h2>
            <p className="text-ink-muted mb-10 max-w-lg mx-auto">
              Add your brand, run the first analysis, and get a clear read on your AI search presence.
            </p>
            <button
              onClick={() => navigate("/login")}
              className="group inline-flex items-center gap-2 px-8 py-4 rounded-xl bg-brand text-white font-semibold text-sm hover:bg-brand-dark transition-all shadow-lift hover:-translate-y-0.5"
            >
              Get started
              <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
            </button>
          </div>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="bg-white border-t border-gray-100 py-10 px-6">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-ink-muted">
          <AurigaLogo height={20} />
          <p>© {new Date().getFullYear()} Auriga IT Consulting Pvt. Ltd. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}

/* ─── Helpers ─── */

function SectionLabel({ children }: { children: string }) {
  return (
    <p className="text-center text-xs font-semibold text-brand uppercase tracking-widest">{children}</p>
  );
}

function RevealCard({
  children, delay = 0, className = "",
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  const { ref, visible } = useReveal();
  return (
    <div
      ref={ref}
      className={`rounded-card border border-gray-100 bg-surface shadow-card hover:shadow-soft p-6 transition-all duration-700 ${
        visible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-6"
      } ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

/* ─── Illustrative dashboard preview (placeholder data, UI only) ─── */
function DashboardPreview() {
  const { ref, visible } = useReveal();
  const sov = [
    { label: "Your brand", pct: 38, you: true },
    { label: "Competitor A", pct: 27, you: false },
    { label: "Competitor B", pct: 21, you: false },
    { label: "Competitor C", pct: 14, you: false },
  ];
  return (
    <div
      ref={ref}
      className={`rounded-card border border-gray-200 bg-white shadow-soft overflow-hidden transition-all duration-700 ${
        visible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-8"
      }`}
    >
      {/* window chrome */}
      <div className="flex items-center gap-2 px-4 h-10 border-b border-gray-100 bg-canvas">
        <span className="h-2.5 w-2.5 rounded-full bg-gray-300" />
        <span className="h-2.5 w-2.5 rounded-full bg-gray-300" />
        <span className="h-2.5 w-2.5 rounded-full bg-gray-300" />
        <span className="ml-3 text-[11px] font-medium text-ink-muted">Auriga GEO · Visibility</span>
        <span className="ml-auto text-[10px] font-semibold uppercase tracking-wider text-brand bg-brand-tint rounded px-2 py-0.5">
          Preview
        </span>
      </div>

      <div className="p-5 grid md:grid-cols-3 gap-5">
        {/* GEO score */}
        <div className="rounded-xl border border-gray-100 p-5 flex flex-col items-center justify-center text-center">
          <ScoreRing value={72} />
          <p className="mt-3 text-sm font-semibold text-ink">GEO Score</p>
          <p className="text-xs text-ink-muted">AI readiness across 6 checks</p>
        </div>

        {/* Share of voice */}
        <div className="md:col-span-2 rounded-xl border border-gray-100 p-5">
          <p className="text-sm font-semibold text-ink mb-4">Share of voice in AI answers</p>
          <div className="space-y-3">
            {sov.map((row) => (
              <div key={row.label} className="flex items-center gap-3">
                <span className={`w-28 text-xs ${row.you ? "font-semibold text-ink" : "text-ink-muted"}`}>
                  {row.label}
                </span>
                <div className="flex-1 h-2.5 rounded-full bg-gray-100 overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-1000"
                    style={{
                      width: visible ? `${row.pct}%` : "0%",
                      background: row.you ? "#0088FE" : "#CBD5E1",
                    }}
                  />
                </div>
                <span className="w-9 text-right text-xs tabular-nums text-ink-muted">{row.pct}%</span>
              </div>
            ))}
          </div>

          {/* engine readiness chips */}
          <div className="mt-5 pt-4 border-t border-gray-100 flex flex-wrap gap-2">
            {ENGINES.map(({ name, color }) => (
              <span key={name} className="inline-flex items-center gap-1.5 text-[11px] font-medium text-ink-muted rounded-full border border-gray-200 px-2.5 py-1">
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
                {name}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function ScoreRing({ value }: { value: number }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  const { ref, visible } = useReveal();
  return (
    <div ref={ref} className="relative h-24 w-24">
      <svg viewBox="0 0 80 80" className="h-24 w-24 -rotate-90">
        <circle cx="40" cy="40" r={r} fill="none" stroke="#EAF4FE" strokeWidth="8" />
        <circle
          cx="40" cy="40" r={r} fill="none" stroke="#0088FE" strokeWidth="8" strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={visible ? c * (1 - value / 100) : c}
          style={{ transition: "stroke-dashoffset 1.2s ease" }}
        />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-xl font-extrabold text-ink">
        {value}
      </span>
    </div>
  );
}
