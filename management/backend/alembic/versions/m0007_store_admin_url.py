"""Alamat web admin POS tiap toko tertaut, dipakai tombol "Kembali ke web admin"; diperbarui setiap kali pengguna masuk dari sana. Sesi juga mencatat pilihan "Ingat saya" dari web admin.

Revision ID: m0007_store_admin_url
Revises: m0006_payment_accounts
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0007_store_admin_url"
down_revision: str | None = "m0006_payment_accounts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"


SESSION_FUNCTION = """
CREATE FUNCTION mgmt_session(session_hash text)
  RETURNS TABLE (account_id uuid, business_id uuid, last_seen_at timestamptz, expires_at timestamptz{extra_column})
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
  $f$ SELECT s.account_id, s.business_id, s.last_seen_at, s.expires_at{extra_select} FROM account_sessions s WHERE s.id = session_hash AND s.revoked_at IS NULL $f$;
REVOKE ALL ON FUNCTION mgmt_session(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION mgmt_session(text) TO mgmt_runtime;
"""


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("ALTER TABLE account_sessions ADD COLUMN IF NOT EXISTS remembered boolean NOT NULL DEFAULT false")
    op.execute("DROP FUNCTION IF EXISTS mgmt_session(text)")
    op.execute(SESSION_FUNCTION.format(extra_column=", remembered boolean", extra_select=", s.remembered"))
    op.execute("ALTER TABLE store_links ADD COLUMN IF NOT EXISTS pos_admin_url text CONSTRAINT check_store_links_pos_admin_url_length CHECK (char_length(pos_admin_url) <= 300)")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("DROP FUNCTION IF EXISTS mgmt_session(text)")
    op.execute(SESSION_FUNCTION.format(extra_column="", extra_select=""))
    op.execute("ALTER TABLE account_sessions DROP COLUMN IF EXISTS remembered")
    op.execute("ALTER TABLE store_links DROP COLUMN IF EXISTS pos_admin_url")
