"""Grup Management milik toko dan tanggal nota barang masuk.

Operator menandai toko-toko satu usaha supaya Management bisa menautkannya tanpa akun toko.
Barang masuk boleh memakai tanggal notanya, yang menjadi hari usaha kartu itu.

Revision ID: l2a4c6e8d13b
Revises: k1f3b5d7c02a
"""
from collections.abc import Sequence

from alembic import op

revision: str = "l2a4c6e8d13b"
down_revision: str | Sequence[str] | None = "k1f3b5d7c02a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "check_stores_management_group_format"
# Urutan sumber hari usaha kartu bahan; tanggal nota hanya ada di barang masuk yang dicatat manual.
CARD_DAY = """
CREATE OR REPLACE FUNCTION ingredient_cards_business_day() RETURNS trigger AS $$
BEGIN
    NEW.business_day := COALESCE(
        (SELECT o.business_day FROM orders o WHERE o.id = NEW.order_id),
        (SELECT e.business_day FROM expenses e WHERE e.id = NEW.expense_id),
        {received}
        CASE WHEN TG_OP = 'UPDATE' THEN OLD.business_day END,
        wib_date(NEW.created_at)
    );
    RETURN NEW;
END $$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.execute("SET lock_timeout = '1s'")
    op.execute("ALTER TABLE stores ADD COLUMN IF NOT EXISTS management_group TEXT")
    op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {CHECK}")
    op.execute(f"ALTER TABLE stores ADD CONSTRAINT {CHECK} CHECK (management_group ~ '^[a-z][a-z0-9]{{1,19}}$') NOT VALID")
    op.execute(f"ALTER TABLE stores VALIDATE CONSTRAINT {CHECK}")
    op.execute("ALTER TABLE ingredient_cards ADD COLUMN IF NOT EXISTS received_on date")
    op.execute(CARD_DAY.format(received="NEW.received_on,"))


def downgrade() -> None:
    op.execute("SET lock_timeout = '1s'")
    op.execute(CARD_DAY.format(received=""))
    op.execute("ALTER TABLE ingredient_cards DROP COLUMN IF EXISTS received_on")
    op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {CHECK}")
    op.execute("ALTER TABLE stores DROP COLUMN IF EXISTS management_group")
