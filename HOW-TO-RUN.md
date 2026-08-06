# AirPulse — How to Run (Phase 1: Login + Setup Flow)

## Prerequisites
- Python 3.11+
- Node.js 18+

---

## 1. Backend

```bash
cd "BACKEND"

# First time only — create virtualenv and install deps
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Copy env file (defaults work for local dev)
cp .env.example .env

# Start the server (port 8077)
uvicorn app.main:app --reload --port 8077
```

Verify: `curl http://localhost:8077/api/v1/health` → `{"data":{"status":"ok","env":"dev"},...}`

---

## 2. Frontend

```bash
cd "FRONTEND"

# First time only
npm install

# Start the dev server (port 5173, proxies /api → 8077)
npm run dev
```

Open: `http://localhost:5173`

---

## Flow

1. `/login` — create an account (register tab) or sign in
2. `/setup/brand` — enter your brand name + domain
3. `/setup/competitors` — add competitors (skip is fine)
4. `/setup/topics` — click "Auto-suggest topics" or add manually
5. `/setup/first-run` — choose Analysis + Audit, click Start Now, watch progress bars

The first-run progress is **simulated** (time-based, ~30 s). Real Celery workers and AI/crawler integrations come in later phases.

---

## Type-check / Build

```bash
cd FRONTEND
npm run typecheck   # tsc --noEmit
npm run build       # production bundle → dist/
```
