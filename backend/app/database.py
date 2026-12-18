from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.config import Settings, get_settings


class Base(DeclarativeBase):
    pass


def engine_options(settings: Settings) -> dict:
    """Pool settings for PostgreSQL. pool_pre_ping replaces connections the server has closed
    (a restart, or a hosted database scaling to zero) before they are used."""
    options: dict = {"pool_pre_ping": True}
    if settings.database_url.startswith("postgresql"):
        options.update(
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_recycle=settings.database_pool_recycle_seconds,
        )
    return options


engine = create_engine(get_settings().database_url, **engine_options(get_settings()))
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
