from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchor every path to the repo layout, never to the process CWD. run.sh starts
# uvicorn from the project root with `--app-dir BACKEND` -- that sets the import
# path but NOT the working directory, so a relative env_file=".env" resolved to
# a nonexistent <root>/.env and every setting silently fell back to its default.
# That is how the server ran for days with OPENROUTER_API_KEY unset (and no AI
# platforms configured) while BACKEND/.env had the key all along.
BACKEND_DIR = Path(__file__).resolve().parent.parent   # .../BACKEND
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Absolute for the same reason: a relative sqlite path made the DB depend on
    # where you launched from, which is why both <root>/airpulse.db and
    # BACKEND/airpulse.db exist. <root>/airpulse.db is the real one.
    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT / 'airpulse.db'}"
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    CORS_ORIGINS: str = "http://localhost:5173"
    ENV: str = "dev"

    # Comma-separated list of email domains allowed to self-register (e.g.
    # "aurigait.com"). Empty (the default) means no restriction -- keep that
    # for local dev. Set this in production so the public URL can't be used
    # by strangers to spin up free accounts that burn OPENROUTER_API_KEY.
    ALLOWED_SIGNUP_DOMAINS: str = ""

    # Account-level run quota (PRD: 30 analysis runs / month)
    MONTHLY_RUNS_LIMIT: int = 30

    # Module A -- AI Prompt Executor (Flow 1).
    # Every AI platform is reached through OpenRouter, so ONE key covers all of
    # them. Model slugs are settings (not constants) because OpenRouter renames /
    # retires slugs -- see https://openrouter.ai/api/v1/models for valid values.
    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_MODEL_OPENAI: str = "openai/gpt-4o-mini"
    OPENROUTER_MODEL_GEMINI: str = "google/gemini-2.5-flash"
    OPENROUTER_MODEL_PERPLEXITY: str = "perplexity/sonar"
    OPENROUTER_MODEL_SENTIMENT: str = "anthropic/claude-haiku-4.5"

    # Ground the prompt-executor models in live web search. Without it only
    # Perplexity (natively search-backed) returned any sources -- gpt-4o-mini and
    # gemini-flash answered from weights alone and produced 0 citations across 11
    # responses each, so the Citation tab looked Perplexity-only. OpenRouter bills
    # web search on top of tokens, hence the switch.
    OPENROUTER_WEB_SEARCH: bool = True
    # Results per search. OpenRouter's default is 5; higher = more citations, more cost.
    OPENROUTER_WEB_SEARCH_RESULTS: int = 5
    ANALYSIS_MAX_CONCURRENCY: int = 8
    MAX_EXECUTIONS_PER_RUN: int = 200
    SENTIMENT_BETA_ENABLED: bool = False

    # Company profile (services/company_profile.py) -- a short summary of what an
    # owned brand does, crawled from its own site once per brand and cached. Used
    # ONLY as grounding context for the citation judge below; never used to write
    # the brand's tracked prompts, which stay user-authored.
    COMPANY_PROFILE_MAX_PAGES: int = 4
    OPENROUTER_MODEL_PROFILE: str = "anthropic/claude-haiku-4.5"

    # Citation judge (services/citation_judge.py) -- an LLM call that re-checks a
    # regex "mentioned" match against the company profile: is this a genuine,
    # on-topic reference to THIS company, or a namesake collision / dismissive
    # aside the string match can't tell apart? Same Beta-gate discipline as
    # SENTIMENT_BETA_ENABLED: fires only on rows the cheap match already flagged
    # (cost scales with mention rate, not prompt count), writes an additive
    # CitationVerdict row, and is NOT read by scoring.py until a manual eval
    # (labelled sample, agreement vs. human judgement) says it's trustworthy --
    # see BACKEND/eval_citation_judge.py.
    CITATION_JUDGE_ENABLED: bool = False
    OPENROUTER_MODEL_JUDGE: str = "anthropic/claude-haiku-4.5"

    # Module B -- Brand Authority (open item #2: free-tier data source)
    OPEN_PAGE_RANK_API_KEY: str | None = None
    AUTHORITY_PROVIDER: str = "open_page_rank"
    AUTHORITY_CACHE_DAYS: int = 30

    # Citation-evidence authority proxy (services/authority/proxy.py), used when
    # no OPEN_PAGE_RANK_API_KEY is set. It verifies each cited third-party page
    # actually names the brand before counting it, which needs one HTTP fetch
    # per previously-unseen URL -- cached permanently in CitedPageCache, so only
    # the first run after new citations appear pays the cost.
    AUTHORITY_VERIFY_TIMEOUT: float = 6.0
    AUTHORITY_VERIFY_CONCURRENCY: int = 8
    # Safety cap per refresh, so a brand with a huge citation corpus can't turn
    # one audit into thousands of outbound requests.
    AUTHORITY_VERIFY_MAX_PAGES: int = 150
    # Stored per page. Generous on purpose: "Top 50 companies in India" listicles
    # are exactly the pages we need to scan, and the brand is often near the
    # bottom -- truncating short would produce false "doesn't mention you".
    AUTHORITY_PAGE_TEXT_CAP: int = 40000

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_signup_domains_list(self) -> list[str]:
        return [d.strip().lower().lstrip("@") for d in self.ALLOWED_SIGNUP_DOMAINS.split(",") if d.strip()]


settings = Settings()
