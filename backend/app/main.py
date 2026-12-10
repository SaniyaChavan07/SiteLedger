from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.routers import attachments, auth, budgets, expenses, sites, suppliers, users
from app.routers import approvals, payments, dashboard, site_types
from app.routers import activity
from app.routers import reports
from app.routers import notifications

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
)


app.include_router(auth.router)
app.include_router(sites.router)
app.include_router(site_types.router)
app.include_router(users.router)
app.include_router(suppliers.router)
app.include_router(budgets.router)
app.include_router(approvals.router)   # must come before expenses (shares prefix)
app.include_router(expenses.router)
app.include_router(attachments.router)
app.include_router(payments.router)
app.include_router(payments.global_payments_router)
app.include_router(dashboard.router)
app.include_router(activity.router)
app.include_router(reports.router)
app.include_router(notifications.router)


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

        return {
            "status": "ok",
            "database": "connected",
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable",
        )
