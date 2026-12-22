"""Palet dan nama toko tertaut serta toko tempat tiap sesi masuk, supaya web Management memakai palet toko itu.

Revision ID: m0008_store_brand
Revises: m0007_store_admin_url
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0008_store_brand"
down_revision: str | None = "m0007_store_admin_url"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"
FOREIGN_KEY = "fk_account_sessions_store_link_id_store_links"


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(
        "ALTER TABLE store_links ADD COLUMN IF NOT EXISTS brand jsonb "
        "CONSTRAINT check_store_links_brand_shape CHECK (brand IS NULL OR (jsonb_typeof(brand) = 'object' AND pg_column_size(brand) <= 4096))"
    )
    op.execute("ALTER TABLE account_sessions ADD COLUMN IF NOT EXISTS store_link_id uuid")
    op.execute("CREATE INDEX IF NOT EXISTS index_account_sessions_on_store_link_id ON account_sessions (store_link_id)")
    op.execute(
        f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{FOREIGN_KEY}') THEN "
        f"ALTER TABLE account_sessions ADD CONSTRAINT {FOREIGN_KEY} FOREIGN KEY (store_link_id) REFERENCES store_links (id) ON DELETE SET NULL NOT VALID; END IF; END $$"
    )
    op.execute(f"ALTER TABLE account_sessions VALIDATE CONSTRAINT {FOREIGN_KEY}")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(f"ALTER TABLE account_sessions DROP CONSTRAINT IF EXISTS {FOREIGN_KEY}")
    op.execute("DROP INDEX IF EXISTS index_account_sessions_on_store_link_id")
    op.execute("ALTER TABLE account_sessions DROP COLUMN IF EXISTS store_link_id")
    op.execute("ALTER TABLE store_links DROP COLUMN IF EXISTS brand")
