"""Standard response envelope: { data, meta:{requestId,timestamp}, errors:[] }."""
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def _meta() -> dict:
    return {"requestId": uuid4().hex, "timestamp": datetime.now(timezone.utc).isoformat()}


def envelope(data: Any = None, *, extra_meta: dict | None = None) -> dict:
    meta = _meta()
    if extra_meta:
        meta.update(extra_meta)
    return {"data": data, "meta": meta, "errors": []}


def error_response(status_code: int, code: str, message: str, *, field: str | None = None,
                   extra: dict | None = None) -> JSONResponse:
    err: dict = {"code": code, "message": message}
    if field:
        err["field"] = field
    if extra:
        err.update(extra)
    return JSONResponse(status_code=status_code, content={"data": None, "meta": _meta(), "errors": [err]})


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, *, field: str | None = None,
                 extra: dict | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field = field
        self.extra = extra


def register_exception_handlers(app) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return error_response(exc.status_code, exc.code, exc.message, field=exc.field, extra=exc.extra)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:]) or None
        return error_response(422, "VALIDATION_ERROR", first.get("msg", "Invalid input"), field=field)
