import logging
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import SessionLocal, get_db
from app.models import ActivityLog
from app.routers import (
    approvals, auth, budgets, dashboard,
    expenses, invoices, payments, reports, site_types,
    sites, suppliers, translate, users,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url="/docs" if settings.app_env == "development" else None,
    redoc_url="/redoc" if settings.app_env == "development" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=86400,
)

# ── API routers — registered first so they always take priority ───────────────
app.include_router(auth.router)
app.include_router(sites.router)
app.include_router(site_types.router)
app.include_router(users.router)
app.include_router(suppliers.router)
app.include_router(budgets.router)
app.include_router(approvals.router)
app.include_router(expenses.router)
app.include_router(payments.router)
app.include_router(payments.global_payments_router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(invoices.router)
app.include_router(translate.router)


def _record_activity(
    *,
    method: str,
    path: str,
    status_code: int,
    duration_ms: int,
    actor_user_id: int | None = None,
    error_type: str | None = None,
) -> None:
    if status_code >= 500:
        level = "ERROR"
    elif status_code >= 400:
        level = "WARNING"
    else:
        level = "INFO"

    db = SessionLocal()
    try:
        db.add(
            ActivityLog(
                level=level,
                method=method,
                path=path[:500],
                status_code=status_code,
                actor_user_id=actor_user_id,
                description=(
                    f"{method} {path[:500]} completed with status {status_code}"
                    if error_type is None
                    else f"{method} {path[:500]} failed with {error_type}"
                )[:1000],
                metadata_json={
                    "duration_ms": duration_ms,
                    **({("error_type"): error_type} if error_type else {}),
                },
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist application activity log")
    finally:
        db.close()


@app.middleware("http")
async def record_application_activity(request: Request, call_next):
    started = time.perf_counter()
    actor_user_id = None
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        try:
            actor_user_id = decode_access_token(authorization.split(None, 1)[1])
        except Exception:
            actor_user_id = None
    try:
        response = await call_next(request)
        status_code = response.status_code
        error_type = None
    except Exception as exc:
        status_code = 500
        error_type = type(exc).__name__
        await run_in_threadpool(
            _record_activity,
            method=request.method,
            path=request.url.path,
            status_code=status_code,
            duration_ms=int((time.perf_counter() - started) * 1000),
            actor_user_id=actor_user_id,
            error_type=error_type,
        )
        raise

    await run_in_threadpool(
        _record_activity,
        method=request.method,
        path=request.url.path,
        status_code=status_code,
        duration_ms=int((time.perf_counter() - started) * 1000),
        actor_user_id=actor_user_id,
    )
    return response


# ── Health endpoints ──────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@app.get("/health/database", tags=["Health"])
def database_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database connection unavailable")


# ── Production: serve React build — MUST be last so API routes win ────────────
if settings.app_env == "production":
    _DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if _DIST.is_dir():
        # Serve any real file that exists in dist/ (assets, favicon, etc.).
        # If the path doesn't exist as a file, return index.html so React
        # Router handles the route (fixes 404 on browser refresh).
        @app.get("/{full_path:path}", include_in_schema=False)
        async def _spa(full_path: str):
            candidate = _DIST / full_path
            if candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(_DIST / "index.html"))
