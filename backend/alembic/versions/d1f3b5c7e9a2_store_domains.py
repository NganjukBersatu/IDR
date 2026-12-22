"""toko: alamat (host) setiap toko, untuk mengenali toko sebelum masuk (tahap 2)

Revision ID: d1f3b5c7e9a2
Revises: c9e1a3b5d7f2
Create Date: 2026-11-30 15:30:00.000000

Satu host hanya milik satu toko. Tabel ini dibaca sebelum konteks toko diketahui, jadi tidak memakai RLS dan aplikasi hanya boleh
membacanya; menambah atau mengubah host dilakukan operator lewat role pemilik.
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'd1f3b5c7e9a2'
down_revision: str | Sequence[str] | None = 'c9e1a3b5d7f2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
ROLE = "app_runtime"

CREATE_DOMAINS = """
CREATE TABLE IF NOT EXISTS store_domains (
    host TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    store_id TEXT NOT NULL,
    CONSTRAINT fk_store_domains_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE RESTRICT,
    CONSTRAINT check_store_domains_host_format CHECK (host ~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*(:[0-9]{1,5})?$' AND char_length(host) <= 253)
)
"""
STORE_INDEX = "CREATE INDEX IF NOT EXISTS index_store_domains_on_store_id ON store_domains (store_id)"


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute(CREATE_DOMAINS)
    op.execute(STORE_INDEX)
    # Hak bawaan skema memberi app_runtime hak tulis ke tabel baru; daftar host hanya diubah operator.
    op.execute(f"REVOKE INSERT, UPDATE, DELETE ON store_domains FROM {ROLE}")
    op.execute(f"GRANT SELECT ON store_domains TO {ROLE}")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("DROP TABLE IF EXISTS store_domains")
