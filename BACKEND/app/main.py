from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, brands, runs, geo_audit, visibility
from app.config import settings
from app.db import create_db_and_tables, reset_orphaned_runs
from app.envelope import envelope, register_exception_handlers


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_db_and_tables()
    reset_orphaned_runs()
    yield


app = FastAPI(title="Auriga GEO API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(brands.router)
app.include_router(runs.router)
app.include_router(geo_audit.router)
app.include_router(visibility.router)


@app.get("/api/v1/health")
def health():
    return envelope({"status": "ok", "env": settings.ENV})
