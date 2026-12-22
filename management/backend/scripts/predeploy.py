"""Pra-deploy Management: database dibuat bila belum ada, migrasi dengan koneksi pemilik, lalu kata sandi role mgmt_runtime dipasang dari APP_DB_PASSWORD.

Dijalankan Railway sebelum versi baru menerima permintaan; gagal di sini menghentikan deploy, jadi versi lama tetap melayani.
"""

import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from alembic import command

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.settings import settings  # noqa: E402

ROLE = "mgmt_runtime"
# Database bawaan setiap server Postgres, dipakai hanya untuk membuat database Management.
MAINTENANCE_DATABASE = "postgres"


def create_database_if_missing(url: URL) -> None:
    """Server Postgres dipakai bersama kasir, jadi database Management dibuat di sini saat deploy pertama."""
    engine = create_engine(url.set(database=MAINTENANCE_DATABASE), isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        exists = connection.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}).scalar_one_or_none()
        if exists is None:
            quoted = connection.execute(text("SELECT quote_ident(:name)"), {"name": url.database}).scalar_one()
            connection.exec_driver_sql(f"CREATE DATABASE {quoted}")
    engine.dispose()


def main() -> None:
    if not settings.app_db_password:
        raise SystemExit("APP_DB_PASSWORD belum diatur: isi dengan kata sandi acak minimal 32 karakter untuk role mgmt_runtime")
    url = make_url(settings.database_url)
    create_database_if_missing(url)
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    engine = create_engine(url)
    with engine.begin() as connection:
        # Kata sandi dikirim sebagai literal yang di-quote Postgres sendiri, tidak pernah disusun dari teks mentah.
        quoted = connection.execute(text("SELECT quote_literal(:password)"), {"password": settings.app_db_password}).scalar_one()
        connection.exec_driver_sql(f"ALTER ROLE {ROLE} LOGIN PASSWORD {quoted}")
        # Role lain di server bersama (role aplikasi kasir) tidak boleh membuka database ini.
        database = connection.execute(text("SELECT quote_ident(current_database())")).scalar_one()
        connection.exec_driver_sql(f"REVOKE CONNECT ON DATABASE {database} FROM PUBLIC")
        connection.exec_driver_sql(f"GRANT CONNECT ON DATABASE {database} TO {ROLE}")
    engine.dispose()


if __name__ == "__main__":
    main()
