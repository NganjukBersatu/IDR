"""Database engine, session, and declarative base owned by v2."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core import cache, money_trail, query_budget, stores
from app.core.demo import state as demo_state
from app.core.settings import settings

POOL_SIZE = 3
POOL_OVERFLOW = 2


# Proses seed pembangun snapshot demo hanya melihat skema bangunnya, sehingga tidak pernah menulis ke data asli.
SEED_CONNECT_ARGS = {"options": f"-c search_path={settings.seed_schema},public"} if settings.seed_schema else {}
# Dengan APP_DB_PASSWORD aplikasi login sebagai app_runtime sendiri; tanpanya (lokal) koneksi pemilik berpindah role lewat SET ROLE.
DIRECT_RUNTIME = bool(settings.app_db_password)
RUNTIME_URL = stores.runtime_url(settings.database_url, settings.app_db_password) if DIRECT_RUNTIME else settings.database_url
engine = create_engine(RUNTIME_URL, pool_pre_ping=True, pool_size=POOL_SIZE, max_overflow=POOL_OVERFLOW, connect_args=SEED_CONNECT_ARGS)
query_budget.install(engine)
cache.install(engine)
money_trail.install(engine)
demo_state.install(engine)
stores.install(engine, switch_role=not DIRECT_RUNTIME)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Maps tables of the shared database; v2 creates its own tables only through its alembic folder, never from this metadata."""


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
