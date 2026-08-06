"""Pydantic request/response schemas (camelCase out for the frontend)."""
from pydantic import BaseModel, EmailStr, Field, field_validator


def _camel(s: str) -> str:
    head, *rest = s.split("_")
    return head + "".join(w.capitalize() for w in rest)


class CamelModel(BaseModel):
    model_config = {
        "alias_generator": _camel,
        "populate_by_name": True,
        "from_attributes": True,
    }


# ---- auth ----
class RegisterIn(CamelModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    org_name: str = Field(min_length=1, max_length=120)


class LoginIn(CamelModel):
    email: EmailStr
    password: str


class UserOut(CamelModel):
    id: str
    email: str
    org_id: str


class OrgOut(CamelModel):
    id: str
    name: str
    monthly_runs_limit: int
    monthly_runs_used: int


class TokenOut(CamelModel):
    access_token: str
    user: UserOut


class BrandOut(CamelModel):
    id: str
    name: str
    domain: str
    logo_url: str | None = None
    is_owner: bool
    onboarded: bool


class MeOut(CamelModel):
    user: UserOut
    org: OrgOut
    brands: list[BrandOut]
    setup_complete: bool


# ---- setup ----
class BrandCreateIn(CamelModel):
    name: str = Field(min_length=1, max_length=120)
    domain: str = Field(min_length=3, max_length=255)
    logo_url: str | None = None


class CompetitorCreateIn(CamelModel):
    name: str = Field(min_length=1, max_length=120)
    domain: str = Field(min_length=3, max_length=255)


class CompetitorUpdateIn(CamelModel):
    """Both fields optional -- the settings editor can rename a competitor
    without touching its domain, and vice versa."""
    name: str | None = Field(default=None, min_length=1, max_length=120)
    domain: str | None = Field(default=None, min_length=3, max_length=255)


class PromptIn(CamelModel):
    id: str | None = None
    text: str = Field(min_length=10, max_length=500)


class TopicIn(CamelModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    prompts: list[PromptIn] = Field(default_factory=list)

    @field_validator("prompts", mode="before")
    @classmethod
    def _coerce_string_prompts(cls, v):
        """Accept both list[str] (the legacy setup-wizard/suggest_topics shape)
        and list[PromptIn] (id-preserving) -- keeps this endpoint shippable
        without a lockstep frontend deploy. Do not remove without also
        updating every caller that still posts plain strings."""
        return [{"text": p} if isinstance(p, str) else p for p in (v or [])]


class TopicsSaveIn(CamelModel):
    topics: list[TopicIn]


class SuggestedTopicOut(CamelModel):
    name: str
    prompts: list[str]
    # False = prompts never name the brand, so they can drive the AI Citation
    # score. True = branded prompts, kept for positioning but score-excluded.
    branded: bool = False


class CompanyProfileOut(CamelModel):
    summary: str
    source_urls: list[str]
    is_fallback: bool
    generated_at: str


class PromptOut(CamelModel):
    id: str
    text: str
    status: str


class TopicOut(CamelModel):
    id: str
    name: str
    status: str
    prompts: list[PromptOut]


# ---- visibility / prompts ----
# Moved here from api/visibility.py so requests share the alias_generator
# convention (wire stays camelCase via _camel; populate_by_name=True also
# accepts snake_case, e.g. topic_id, on input). Response bodies in
# services/visibility.py stay hand-built camelCase dicts -- see that module's
# docstring for why that half of the normalisation is intentionally skipped.
class PromptCreateIn(CamelModel):
    topic_id: str
    text: str = Field(min_length=1, max_length=500)


class PromptUpdateIn(CamelModel):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    status: str | None = None
    topic_id: str | None = None


# ---- runs ----
class FirstRunIn(CamelModel):
    brand_id: str
    run_analysis: bool = True
    run_audit: bool = True


class RunRefOut(CamelModel):
    run_id: str
    kind: str           # "analysis" | "audit"
    status: str
    estimated_seconds: int


class RunStatusOut(CamelModel):
    run_id: str
    kind: str
    status: str
    completed: int
    total: int
    percent: int
    error: str | None = None    # why a failed run failed, for display
