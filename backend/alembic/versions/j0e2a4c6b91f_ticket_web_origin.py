"""alamat web admin dan pilihan "Ingat saya" pada tiket masuk Management, dan jumlah rupiah pajak serta layanan per pesanan

Revision ID: j0e2a4c6b91f
Revises: i9d1f3b5a89e
Create Date: 2026-12-11 09:00:00.000000

Pesanan lama bernilai 0, jadi dianggap tanpa pajak yang ditambahkan di atas harga.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "j0e2a4c6b91f"
down_revision: str | Sequence[str] | None = "i9d1f3b5a89e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '60s'")


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS tax_amount NUMERIC(12,2) NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS service_amount NUMERIC(12,2) NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE management_tickets ADD COLUMN IF NOT EXISTS web_origin TEXT CONSTRAINT check_management_tickets_web_origin_length CHECK (char_length(web_origin) <= 300)")
    op.execute("ALTER TABLE management_tickets ADD COLUMN IF NOT EXISTS remembered BOOLEAN NOT NULL DEFAULT false")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("ALTER TABLE management_tickets DROP COLUMN IF EXISTS remembered")
    op.execute("ALTER TABLE management_tickets DROP COLUMN IF EXISTS web_origin")
    op.execute("ALTER TABLE orders DROP COLUMN IF EXISTS service_amount")
    op.execute("ALTER TABLE orders DROP COLUMN IF EXISTS tax_amount")
