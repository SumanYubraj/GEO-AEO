# Auriga GEO

A GEO/AEO (Generative / Answer Engine Optimisation) platform: it measures how visible a
brand is inside AI answers, and audits whether its website is technically ready to be
cited by AI engines.

Two modules:

- **GEO Audit** — crawls the brand's site, scores it across six weighted dimensions, and
  produces a prioritised action plan. One "Re-run Audit" also triggers the AI Visibility
  analysis and a Brand Authority refresh, so every number stays in step.
- **AI Visibility** — asks ChatGPT, Gemini and Perplexity the brand's tracked prompts and
  reports competitor share of voice, citation share, brand authority, and per-prompt
  performance.

## Stack

| | |
|---|---|
| Backend | Python · FastAPI · SQLModel · SQLite |
| Frontend | React · TypeScript · Vite · Tailwind · Recharts |
| AI engines | OpenAI, Gemini, Perplexity — all via a single OpenRouter key |

## Running locally

**Backend**

```bash
cd BACKEND
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then add your OPENROUTER_API_KEY
uvicorn app.main:app --reload
```

**Frontend**

```bash
cd FRONTEND
npm install
npm run dev
```

Or use the helper at the repo root:

```bash
./run.sh
```

## Configuration

All settings live in `BACKEND/.env` — copy `BACKEND/.env.example` and fill it in.
The only required value is `OPENROUTER_API_KEY`; everything else has a working default.

Two features are deliberately behind flags, both off by default until their accuracy has
been evaluated against human labels:

- `SENTIMENT_BETA_ENABLED` — sentiment classification of AI answers
- `CITATION_JUDGE_ENABLED` — LLM verification that a brand mention is genuine and on-topic

## The six GEO Audit dimensions

| Dimension | Weight | Source |
|---|---|---|
| AI Citation | 25% | Unbranded prompt executions — does the engine name you unprompted? |
| Brand Authority | 20% | Verified third-party pages cited by AI engines |
| Content Credibility | 20% | Crawl: authorship, statistics, depth, E-E-A-T signals |
| AI Platform Presence | 15% | robots.txt AI-bot rules, llms.txt, sitemap |
| Structured Data | 10% | Schema.org / JSON-LD coverage |
| Technical Health | 10% | HTTPS, load time, canonicals, heading structure |

Dimensions that cannot be measured yet report as *pending* rather than zero, and the
overall score is renormalised over whatever could actually be measured.

## Repository layout

```
BACKEND/     FastAPI app — api/, services/ (crawl, engines, authority, scoring)
FRONTEND/    React app  — pages/, components/
```

## Notes

`airpulse.db` and `BACKEND/.env` are intentionally untracked — they hold local state and
live credentials respectively. A fresh clone creates its own database on first run.
