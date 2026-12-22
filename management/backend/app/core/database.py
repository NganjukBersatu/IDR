"""Mesin database, sesi, dan pemasangan konteks penyewa ke setiap transaksi.

Aplikasi berjalan sebagai role mgmt_runtime (bukan pemilik tabel), sehingga Row Level Security membatasi setiap baca dan tulis ke akun
dan usaha yang tercatat di sesi database itu; koneksi pemilik hanya dipakai migrasi.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry

from app.core.settings import settings

RUNTIME_ROLE = "mgmt_runtime"
POOL_SIZE = 5
POOL_OVERFLOW = 5
# Batas statement 500 ms dan kunci 1 detik (aturan 4.1 dan 4.10.6); transaksi menganggur diputus supaya tidak menahan kunci.
CONNECT_OPTIONS = "-c statement_timeout=500 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=10000"
BIND = "SELECT set_config('app.account_id', %(account)s, true), set_config('app.business_id', %(business)s, true)"
ACCOUNT_KEY = "account_id"
BUSINESS_KEY = "business_id"

# Dengan APP_DB_PASSWORD aplikasi login sebagai mgmt_runtime; tanpanya (lokal) koneksi pemilik berpindah role lewat SET ROLE.
DIRECT_RUNTIME = bool(settings.app_db_password)
RUNTIME_URL = make_url(settings.database_url).set(username=RUNTIME_ROLE, password=settings.app_db_password) if DIRECT_RUNTIME else make_url(settings.database_url)
engine = create_engine(RUNTIME_URL, pool_pre_ping=True, pool_size=POOL_SIZE, max_overflow=POOL_OVERFLOW, pool_recycle=1800, connect_args={"options": CONNECT_OPTIONS})

if not DIRECT_RUNTIME:

    @event.listens_for(engine, "connect")
    def _runtime_role(dbapi_connection: DBAPIConnection, _record: ConnectionPoolEntry) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute(f"SET ROLE {RUNTIME_ROLE}")
        cursor.close()
        dbapi_connection.commit()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Peta tabel; tabel hanya dibuat lewat folder alembic, tidak pernah dari metadata ini."""


@event.listens_for(SessionLocal, "after_begin")
def _bind_tenant(session: Session, _transaction: SessionTransaction, connection: Connection) -> None:
    """Setiap transaksi membawa akun dan usaha sesinya; tanpa nilai, RLS tidak memperlihatkan baris penyewa apa pun."""
    connection.exec_driver_sql(BIND, {"account": session.info.get(ACCOUNT_KEY, ""), "business": session.info.get(BUSINESS_KEY, "")})


def act_as(db: Session, *, account_id: str | None, business_id: str | None) -> None:
    """Menetapkan penyewa sesi database; transaksi yang sedang terbuka ikut berpindah, jadi satu transaksi bisa membuat usaha lalu mengisinya."""
    db.info[ACCOUNT_KEY] = account_id or ""
    db.info[BUSINESS_KEY] = business_id or ""
    if db.in_transaction():
        db.connection().exec_driver_sql(BIND, {"account": db.info[ACCOUNT_KEY], "business": db.info[BUSINESS_KEY]})


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
