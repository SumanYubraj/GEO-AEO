from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.db import get_session
from app.envelope import AppError
from app.models import Brand, Organization, User
from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if creds is None:
        raise AppError(401, "AUTH_REQUIRED", "Authentication required")
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise AppError(401, "AUTH_EXPIRED", "Token expired")
    except jwt.PyJWTError:
        raise AppError(401, "AUTH_INVALID", "Invalid token")
    user = session.get(User, payload.get("sub"))
    if user is None:
        raise AppError(401, "AUTH_INVALID", "User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_org(session: SessionDep, user: CurrentUser) -> Organization:
    org = session.get(Organization, user.org_id)
    if org is None:
        raise AppError(401, "AUTH_INVALID", "Organization not found")
    return org


CurrentOrg = Annotated[Organization, Depends(get_current_org)]


def get_owned_brand(session: Session, org_id: str, brand_id: str) -> Brand:
    """Load a brand and assert it belongs to the caller's org (tenancy guard)."""
    brand = session.get(Brand, brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Brand not found")
    return brand
