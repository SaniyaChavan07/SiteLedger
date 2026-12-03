from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


# Shared declarative base — every model inherits from this.
class Base(DeclarativeBase):
    pass


# Create the SQLAlchemy engine.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)


# Create a factory that produces database sessions.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


# FastAPI will use this dependency to manage database sessions.
def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
