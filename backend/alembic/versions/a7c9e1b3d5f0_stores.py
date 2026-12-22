"""toko: satu sistem untuk banyak toko, tahap 1 (pemilik setiap baris)

Revision ID: a7c9e1b3d5f0
Revises: f6a8c0e2d45b
Create Date: 2026-11-29 14:00:00.000000

Tabel stores dibuat, merek deploy ini (app.core.brand) menjadi toko pertama, dan setiap tabel data mendapat kolom store_id.
Nilai bawaan kolom itu adalah konteks toko transaksi (app.store_id): saat ALTER ia dievaluasi sekali untuk baris lama tanpa menulis
ulang tabel, dan setelahnya per transaksi untuk baris baru, sehingga tulis tanpa konteks toko ditolak NOT NULL.
Foreign key, indeks komposit, dan Row Level Security menyusul di migrasi tahap berikutnya.
"""
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'a7c9e1b3d5f0'
down_revision: str | Sequence[str] | None = 'f6a8c0e2d45b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Nama toko pertama dari merek deploy saat ini; merek per toko kelak tidak lagi berupa berkas, jadi ada cadangan yang bisa diganti operator.
FALLBACK_SLUG = "utama"
FALLBACK_NAME = "Toko Utama"
TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
# Tabel milik sistem, bukan milik satu toko: versi migrasi, status demo, dan daftar toko itu sendiri.
SYSTEM_TABLES = ("stores", "demo_state", "alembic_version", "alembic_version_v2")

CREATE_STORES = """
CREATE TABLE IF NOT EXISTS stores (
    id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    CONSTRAINT check_stores_slug_format CHECK (slug ~ '^[a-z][a-z0-9]{1,19}$'),
    CONSTRAINT check_stores_name_length CHECK (char_length(name) BETWEEN 2 AND 40),
    CONSTRAINT check_stores_status_value CHECK (status IN ('active', 'suspended'))
)
"""
UNIQUE_SLUG = "CREATE UNIQUE INDEX IF NOT EXISTS unique_stores_slug ON stores (slug)"
FIRST_STORE = "INSERT INTO stores (slug, name) VALUES (:slug, :name) ON CONFLICT (slug) DO NOTHING"
# String kosong disamakan dengan tidak ada konteks, supaya konteks yang sengaja dikosongkan tetap ditolak NOT NULL.
STORE_COLUMN = "ALTER TABLE \"{table}\" ADD COLUMN IF NOT EXISTS store_id TEXT NOT NULL DEFAULT NULLIF(current_setting('app.store_id', true), '')"


def _first_store() -> tuple[str, str]:
    try:
        from app.core import brand
    except ImportError:
        return FALLBACK_SLUG, FALLBACK_NAME
    return brand.SLUG, brand.NAME


def _data_tables() -> list[str]:
    names = op.get_bind().scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema() ORDER BY tablename"))
    return [name for name in names if name not in SYSTEM_TABLES]


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    conn = op.get_bind()
    op.execute(CREATE_STORES)
    op.execute(UNIQUE_SLUG)
    slug, name = _first_store()
    conn.execute(text(FIRST_STORE), {"slug": slug, "name": name})
    first = conn.scalar(text("SELECT id FROM stores WHERE slug = :slug"), {"slug": slug})
    conn.execute(text("SELECT set_config('app.store_id', :store, true)"), {"store": first})
    for table in _data_tables():
        op.execute(STORE_COLUMN.format(table=table))


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for table in _data_tables():
        op.execute(f'ALTER TABLE "{table}" DROP COLUMN IF EXISTS store_id')
    op.execute("DROP TABLE IF EXISTS stores")
