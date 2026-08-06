from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from app import services
from app.deps import CurrentOrg, SessionDep, get_owned_brand
from app.envelope import envelope
from app.schemas import FirstRunIn, RunRefOut, RunStatusOut
from app.services import geo_audit as geo_svc

router = APIRouter(prefix="/api/v1", tags=["runs"])


class BrandRef(BaseModel):
    brandId: str


def _analysis_ref(run) -> dict:
    return RunRefOut(run_id=run.id, kind="analysis", status=run.status.value,
                     estimated_seconds=run.estimated_seconds).model_dump(by_alias=True)


def _audit_ref(run) -> dict:
    return RunRefOut(run_id=run.id, kind="audit", status=run.status.value,
                     estimated_seconds=run.estimated_seconds).model_dump(by_alias=True)


@router.get("/analysis/latest")
def latest_analysis(brandId: str, session: SessionDep, org: CurrentOrg):
    status = services.get_latest_analysis_status(session, brandId, org.id)
    return envelope(RunStatusOut(**status).model_dump(by_alias=True) if status else None)


@router.post("/analysis/retrigger")
def retrigger_analysis(body: BrandRef, background_tasks: BackgroundTasks,
                       session: SessionDep, org: CurrentOrg):
    brand = get_owned_brand(session, org.id, body.brandId)
    run = services.trigger_analysis(session, org=org, brand=brand, background_tasks=background_tasks)
    return envelope(_analysis_ref(run))


@router.post("/setup/first-run")
def first_run(body: FirstRunIn, background_tasks: BackgroundTasks,
             session: SessionDep, org: CurrentOrg):
    brand = get_owned_brand(session, org.id, body.brand_id)
    result: dict = {"analysis": None, "audit": None}
    if body.run_analysis:
        result["analysis"] = _analysis_ref(services.trigger_analysis(
            session, org=org, brand=brand, background_tasks=background_tasks,
        ))
    if body.run_audit:
        # bundle_analysis=False -- this wizard step already runs AI Visibility
        # itself via the branch above when checked; letting the audit trigger
        # bundle it too would double-run it whenever both boxes are checked
        # (the default). See trigger_audit_crawl's docstring.
        run, _ = geo_svc.trigger_audit_crawl(
            session, org=org, brand=brand, background_tasks=background_tasks,
            bundle_analysis=False,
        )
        result["audit"] = _audit_ref(run)
    return envelope(result)


@router.get("/runs/{run_id}/status")
def run_status(run_id: str, session: SessionDep, org: CurrentOrg):
    status = services.get_run_status(session, run_id, org.id)
    return envelope(RunStatusOut(**status).model_dump(by_alias=True))
