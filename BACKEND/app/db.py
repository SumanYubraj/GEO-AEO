from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(settings.DATABASE_URL, echo=False, connect_args=connect_args)


def create_db_and_tables() -> None:
    # Import models so SQLModel.metadata is populated before create_all.
    from app import models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


# Columns added to existing tables after those tables shipped. create_all() only
# creates whole tables, never new columns, so a plain nullable ADD COLUMN is
# applied here instead. Keep entries forever -- this runs on every startup and is
# idempotent (existing columns are skipped).
_LATE_COLUMNS: list[tuple[str, str, str]] = [
    ("analysisrun", "error", "VARCHAR"),
    ("promptexecution", "prompt_branded", "BOOLEAN DEFAULT 0"),
    ("geoauditrun", "analysis_run_id", "VARCHAR"),
]


def _add_missing_columns() -> None:
    from sqlalchemy import text

    with engine.begin() as conn:
        for table, column, coltype in _LATE_COLUMNS:
            existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})"))}
            if not existing:
                continue  # table doesn't exist yet -- create_all will have made it with the column
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}"))


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


def reset_orphaned_runs() -> None:
    """Mark runs left 'queued'/'running' by a previous process as failed.

    BackgroundTasks don't survive a process restart, so any run still in a
    non-terminal state at startup is orphaned and will never complete. Flipping
    them to 'failed' stops the frontend from polling them forever.
    """
    from sqlmodel import select

    from app.models import AnalysisRun, GeoAuditRun, RunStatus

    stale = (RunStatus.queued, RunStatus.running)
    with Session(engine) as session:
        for run in session.exec(select(GeoAuditRun).where(GeoAuditRun.status.in_(stale))).all():
            run.status = RunStatus.failed
            run.crawl_status = "failed"
            session.add(run)
        for run in session.exec(select(AnalysisRun).where(AnalysisRun.status.in_(stale))).all():
            run.status = RunStatus.failed
            session.add(run)
        session.commit()
