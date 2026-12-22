"""Merek usaha (nama, palet, logo) disimpan di usaha sendiri, supaya tetap sama walau tautan toko belum ada, dilepas, atau mereknya di sistem POS berubah.

Revision ID: m0010_business_brand
Revises: m0009_ledger_account_delete
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0010_business_brand"
down_revision: str | None = "m0009_ledger_account_delete"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS brand jsonb "
        "CONSTRAINT check_businesses_brand_shape CHECK (brand IS NULL OR (jsonb_typeof(brand) = 'object' AND pg_column_size(brand) <= 4096))"
    )
    # Usaha yang sudah bertaut mengambil merek dari toko tertuanya yang punya merek, lalu tidak mengikuti perubahan sistem POS lagi.
    op.execute("UPDATE businesses b SET brand = (SELECT l.brand FROM store_links l WHERE l.business_id = b.id AND l.brand IS NOT NULL ORDER BY l.linked_at, l.id LIMIT 1) WHERE b.brand IS NULL")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("ALTER TABLE businesses DROP COLUMN IF EXISTS brand")
