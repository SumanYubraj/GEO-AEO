from fastapi import APIRouter

from app import services
from app.deps import CurrentOrg, CurrentUser, SessionDep
from app.envelope import envelope
from app.schemas import (
    BrandOut,
    LoginIn,
    MeOut,
    OrgOut,
    RegisterIn,
    TokenOut,
    UserOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register")
def register(body: RegisterIn, session: SessionDep):
    user, token = services.register(
        session, email=body.email, password=body.password, org_name=body.org_name
    )
    out = TokenOut(access_token=token, user=UserOut.model_validate(user))
    return envelope(out.model_dump(by_alias=True))


@router.post("/login")
def login(body: LoginIn, session: SessionDep):
    user, token = services.login(session, email=body.email, password=body.password)
    out = TokenOut(access_token=token, user=UserOut.model_validate(user))
    return envelope(out.model_dump(by_alias=True))


@router.get("/me")
def me(session: SessionDep, user: CurrentUser, org: CurrentOrg):
    brands = services.owned_brands(session, org.id)
    out = MeOut(
        user=UserOut.model_validate(user),
        org=OrgOut.model_validate(org),
        brands=[BrandOut.model_validate(b) for b in brands],
        setup_complete=services.setup_complete(session, org.id),
    )
    return envelope(out.model_dump(by_alias=True))
