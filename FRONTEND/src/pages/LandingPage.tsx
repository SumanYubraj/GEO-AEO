import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bot, BarChart3, Search, Zap, Globe, ShieldCheck, ArrowRight, ChevronDown, Sparkles,
} from "lucide-react";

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

/* ─── Animated counter ─── */
function Counter({ to, suffix = "" }: { to: number; suffix?: string }) {
  const [val, setVal] = useState(0);
  const { ref, visible } = useReveal();
  useEffect(() => {
    if (!visible) return;
    let start = 0;
    const step = Math.ceil(to / 60);
    const id = setInterval(() => {
      start += step;
      if (start >= to) { setVal(to); clearInterval(id); } else setVal(start);
    }, 16);
    return () => clearInterval(id);
  }, [visible, to]);
  return <span ref={ref}>{val.toLocaleString()}{suffix}</span>;
}

/* ─── Floating AI-engine pill badges ─── */
const ENGINES = [
  { name: "ChatGPT", color: "#10a37f" },
  { name: "Gemini", color: "#4285f4" },
  { name: "Perplexity", color: "#6c47ff" },
  { name: "AI Overviews", color: "#ea4335" },
];

/* ─── Feature cards data ─── */
const FEATURES = [
  {
    Icon: Bot,
    title: "AI Visibility Analysis",
    desc: "See exactly where and how your brand appears inside ChatGPT, Gemini, Perplexity & Google AI Overviews.",
  },
  {
    Icon: ShieldCheck,
    title: "GEO Audit",
    desc: "Crawl your site, score AI-readiness across 6 dimensions, and surface content gaps before competitors exploit them.",
  },
  {
    Icon: Search,
    title: "Competitor Benchmarking",
    desc: "Track how rivals rank in AI responses and discover topics where you can leapfrog them.",
  },
  {
    Icon: BarChart3,
    title: "Real-time Dashboard",
    desc: "Dense, actionable data — share-of-voice trends, mention sentiment, and recommendation frequency — all in one view.",
  },
  {
    Icon: Globe,
    title: "Topic Intelligence",
    desc: "Auto-suggested query topics tuned to your industry so you never miss an emerging conversation.",
  },
  {
    Icon: Zap,
    title: "30-Second First Run",
    desc: "Onboard, configure, and get your first AI visibility report in under a minute.",
  },
];

/* ─── How it works steps ─── */
const HOW = [
  { n: "01", title: "Add your brand", body: "Enter your brand name and domain. We detect your industry automatically." },
  { n: "02", title: "Map competitors & topics", body: "Tell us who you compete with and which query topics matter most." },
  { n: "03", title: "Run the analysis", body: "We simultaneously query every major AI engine and crawl your site." },
  { n: "04", title: "Act on insights", body: "Use prioritised recommendations to climb AI search rankings fast." },
];

/* ─── Social proof ─── */
const TESTIMONIALS = [
  {
    quote: "Within a week of using Auriga GEO we went from invisible to recommended in 3 out of 4 AI engines for our core product queries.",
    name: "Sarah Chen",
    role: "Head of Growth · TechScale",
  },
  {
    quote: "The GEO Audit flagged 40+ content gaps our SEO tool completely missed. It's like having an AI strategist on the team.",
    name: "Marcus Webb",
    role: "VP Marketing · NovaBrand",
  },
  {
    quote: "Competitor benchmarking alone justified the subscription. We finally know *why* rivals outrank us in AI answers.",
    name: "Priya Nair",
    role: "Digital Director · Helix Co.",
  },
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
          scrolled ? "bg-white/90 backdrop-blur shadow-card" : "bg-transparent"
        }`}
      >
        <div className="max-w-6xl mx-auto px-6 flex items-center justify-between h-16">
          <div className="flex items-center gap-2">
            <Sparkles size={20} className="text-brand" />
            <span className="text-lg font-bold text-brand tracking-tight">Auriga GEO</span>
          </div>
          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-ink-muted">
            <a href="#features" className="hover:text-ink transition-colors">Features</a>
            <a href="#how" className="hover:text-ink transition-colors">How it works</a>
            <a href="#proof" className="hover:text-ink transition-colors">Customers</a>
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
              className="px-4 py-2 rounded-md bg-brand text-white text-sm font-semibold hover:bg-brand-dark transition-colors shadow-sm"
            >
              Get started free
            </button>
          </div>
        </div>
      </header>

      {/* ── Hero ── */}
      <section className="relative min-h-screen flex flex-col items-center justify-center text-center px-6 pt-24 pb-20 overflow-hidden">
        {/* Gradient orbs */}
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[500px] bg-brand/10 rounded-full blur-3xl pointer-events-none animate-pulse-slow" />
        <div className="absolute bottom-10 right-10 w-64 h-64 bg-accent/10 rounded-full blur-2xl pointer-events-none animate-pulse-slow" style={{ animationDelay: "1s" }} />

        {/* Badge */}
        <div className="animate-fade-in-down mb-6 inline-flex items-center gap-2 rounded-full border border-brand/20 bg-brand/5 px-4 py-1.5 text-xs font-semibold text-brand uppercase tracking-widest">
          <Sparkles size={12} /> AI-First SEO Platform
        </div>

        {/* Headline */}
        <h1 className="animate-fade-in-up max-w-3xl text-4xl sm:text-5xl md:text-6xl font-bold text-ink leading-tight">
          Own Your Brand in{" "}
          <span className="text-brand relative">
            Every AI Answer
            <span className="absolute -bottom-1 left-0 right-0 h-0.5 bg-brand/40 rounded" />
          </span>
        </h1>

        <p className="animate-fade-in-up animation-delay-200 mt-6 max-w-xl text-base sm:text-lg text-ink-muted leading-relaxed">
          Auriga GEO monitors and optimises how ChatGPT, Gemini, Perplexity, and Google AI Overviews
          mention your brand — so you rank where your buyers are searching.
        </p>

        {/* CTA buttons */}
        <div className="animate-fade-in-up animation-delay-300 mt-10 flex flex-wrap items-center justify-center gap-4">
          <button
            onClick={() => navigate("/login")}
            className="group flex items-center gap-2 px-7 py-3.5 rounded-lg bg-brand text-white font-semibold text-sm hover:bg-brand-dark transition-all shadow-lg shadow-brand/25 hover:shadow-brand/40 hover:-translate-y-0.5"
          >
            Start for free
            <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
          </button>
          <a
            href="#how"
            className="flex items-center gap-2 px-7 py-3.5 rounded-lg border border-gray-200 text-ink text-sm font-semibold hover:border-brand/40 hover:bg-brand/5 transition-all"
          >
            See how it works
          </a>
        </div>

        {/* Floating engine badges */}
        <div className="animate-fade-in animation-delay-500 mt-14 flex flex-wrap justify-center gap-3">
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
        <a href="#stats" className="absolute bottom-8 left-1/2 -translate-x-1/2 text-ink-muted animate-bounce-slow">
          <ChevronDown size={24} />
        </a>
      </section>

      {/* ── Stats bar ── */}
      <section id="stats" className="bg-white border-y border-gray-100 py-14 px-6">
        <div className="max-w-4xl mx-auto grid grid-cols-2 md:grid-cols-4 gap-8 text-center">
          {[
            { label: "Brands monitored", to: 1200, suffix: "+" },
            { label: "AI queries run daily", to: 85000, suffix: "+" },
            { label: "Avg. visibility lift", to: 63, suffix: "%" },
            { label: "Setup time (minutes)", to: 1, suffix: "" },
          ].map(({ label, to, suffix }) => (
            <div key={label}>
              <p className="text-3xl font-bold text-brand">
                <Counter to={to} suffix={suffix} />
              </p>
              <p className="mt-1 text-sm text-ink-muted">{label}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Features ── */}
      <section id="features" className="py-24 px-6">
        <div className="max-w-6xl mx-auto">
          <SectionLabel>Platform features</SectionLabel>
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center">
            Everything you need to win in AI search
          </h2>
          <p className="mt-4 text-center text-ink-muted max-w-xl mx-auto">
            A complete GEO &amp; AEO toolkit — from real-time AI visibility monitoring to deep site audits.
          </p>

          <div className="mt-16 grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ Icon, title, desc }, i) => (
              <RevealCard key={title} delay={i * 80}>
                <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand">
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
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center">
            From setup to insights in minutes
          </h2>

          <div className="mt-16 grid sm:grid-cols-2 gap-6">
            {HOW.map(({ n, title, body }, i) => (
              <RevealCard key={n} delay={i * 100} className="flex gap-4">
                <span className="text-3xl font-bold text-brand/20 leading-none select-none">{n}</span>
                <div>
                  <h3 className="text-base font-semibold text-ink mb-1">{title}</h3>
                  <p className="text-sm text-ink-muted leading-relaxed">{body}</p>
                </div>
              </RevealCard>
            ))}
          </div>
        </div>
      </section>

      {/* ── Testimonials ── */}
      <section id="proof" className="py-24 px-6">
        <div className="max-w-6xl mx-auto">
          <SectionLabel>Customer stories</SectionLabel>
          <h2 className="mt-3 text-3xl sm:text-4xl font-bold text-ink text-center">
            Brands already winning with Auriga GEO
          </h2>

          <div className="mt-16 grid sm:grid-cols-3 gap-6">
            {TESTIMONIALS.map(({ quote, name, role }, i) => (
              <RevealCard key={name} delay={i * 100}>
                <p className="text-sm text-ink leading-relaxed mb-6">"{quote}"</p>
                <div className="flex items-center gap-3 pt-4 border-t border-gray-100">
                  <div className="h-8 w-8 rounded-full bg-brand/10 flex items-center justify-center text-brand text-xs font-bold">
                    {name[0]}
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-ink">{name}</p>
                    <p className="text-xs text-ink-muted">{role}</p>
                  </div>
                </div>
              </RevealCard>
            ))}
          </div>
        </div>
      </section>

      {/* ── CTA banner ── */}
      <section className="bg-brand py-20 px-6 relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(255,255,255,0.08),transparent)]" />
        <div className="max-w-2xl mx-auto text-center relative">
          <h2 className="text-3xl sm:text-4xl font-bold text-white mb-4">
            Ready to be found by AI?
          </h2>
          <p className="text-white/70 mb-10 text-base">
            Join hundreds of brands tracking their AI presence. No credit card required.
          </p>
          <button
            onClick={() => navigate("/login")}
            className="group inline-flex items-center gap-2 px-8 py-4 rounded-lg bg-white text-brand font-semibold text-sm hover:bg-white/90 transition-all shadow-xl"
          >
            Get started free
            <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
          </button>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="bg-white border-t border-gray-100 py-8 px-6">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-ink-muted">
          <div className="flex items-center gap-2">
            <Sparkles size={14} className="text-brand" />
            <span className="font-semibold text-brand">Auriga GEO</span>
            <span>— GEO / AEO Platform</span>
          </div>
          <p>© {new Date().getFullYear()} Auriga. All rights reserved.</p>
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
      className={`rounded-card border border-gray-100 bg-surface shadow-card p-6 transition-all duration-700 ${
        visible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-6"
      } ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}
