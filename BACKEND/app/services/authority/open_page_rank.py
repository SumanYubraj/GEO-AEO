import httpx

from app.config import settings
from app.services.authority.base import AuthorityProvider, AuthorityResult

_URL = "https://openpagerank.com/api/v1.0/getPageRank"
_MAX_DOMAINS_PER_CALL = 100  # Open PageRank's own batching limit


class OpenPageRankProvider(AuthorityProvider):
    """Free tier, Common-Crawl-backed link-graph rank (0-10). Chosen as the
    MVP Brand Authority source (open item #2) -- see the Module A plan for
    why: no credit card, generous daily quota, batchable across a brand + all
    its tracked competitors in one call."""
    name = "open_page_rank"

    def is_configured(self) -> bool:
        return bool(settings.OPEN_PAGE_RANK_API_KEY)

    async def fetch(self, client: httpx.AsyncClient, domains: list[str]) -> dict[str, AuthorityResult]:
        if not self.is_configured():
            return {d: AuthorityResult(None, None, self.name, error="not_configured") for d in domains}

        out: dict[str, AuthorityResult] = {}
        for i in range(0, len(domains), _MAX_DOMAINS_PER_CALL):
            batch = domains[i:i + _MAX_DOMAINS_PER_CALL]
            try:
                resp = await client.get(
                    _URL,
                    headers={"API-OPR": settings.OPEN_PAGE_RANK_API_KEY},
                    params=[("domains[]", d) for d in batch],
                )
                resp.raise_for_status()
                body = resp.json()
                for row in body.get("response", []):
                    domain = row.get("domain")
                    raw = row.get("page_rank_decimal")
                    if domain is None:
                        continue
                    # Open PageRank returns null for domains it has no crawl
                    # data for (very new / low-traffic sites) -- surface as
                    # "no data" rather than a misleading 0.
                    out[domain] = AuthorityResult(
                        score_raw=raw,
                        score_normalized=round(raw * 10) if raw is not None else None,
                        provider=self.name,
                    )
            except Exception as exc:  # noqa: BLE001 -- one bad batch shouldn't crash the whole lookup
                for d in batch:
                    out[d] = AuthorityResult(None, None, self.name, error=str(exc))
        return out
