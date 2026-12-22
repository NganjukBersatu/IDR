"""saklar fitur per toko, alamat Management per toko, dan rincian hitung uang per pecahan saat tutup sesi

Revision ID: k1f3b5d7c02a
Revises: j0e2a4c6b91f
Create Date: 2026-12-12 09:00:00.000000

stores.modules memuat fitur khusus yang dinyalakan operator untuk satu toko; bawaannya kosong, jadi toko lain tidak berubah.
cash_session_counts menyimpan jumlah lembar atau keping per pecahan yang dihitung kasir saat menutup sesi; barisnya bagian dari
sesi itu dan tidak berdiri sendiri, jadi ikut terhapus bersama sesinya.
stores.management_web_url memuat alamat Management milik toko yang web Management-nya dibangun dengan tampilan sendiri; kosong berarti
alamat bersama (MANAGEMENT_WEB_URL).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "k1f3b5d7c02a"
down_revision: str | Sequence[str] | None = "j0e2a4c6b91f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '60s'")
ROLE = "app_runtime"
OWN_STORE = "store_id = current_setting('app.store_id', true)"
ACTION_CHECK = "check_operator_events_action_value"
URL_CHECK = "check_stores_management_web_url_format"
# Asal (skema, host, port) tanpa jalur; sama dengan pemeriksaan di scripts/manage_stores.py.
URL_FORMAT = r"^https?://[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:[0-9]{1,5})?$"
ACTIONS = ("create", "attach_host", "detach_host", "suspend", "activate", "recolor", "recaption", "management")


def _action_check(actions: tuple[str, ...]) -> str:
    allowed = ", ".join(f"'{action}'" for action in actions)
    return f"ALTER TABLE operator_events ADD CONSTRAINT {ACTION_CHECK} CHECK (action IN ({allowed})) NOT VALID"


STATEMENTS = (
    "ALTER TABLE stores ADD COLUMN IF NOT EXISTS modules TEXT[] NOT NULL DEFAULT '{}'",
    "ALTER TABLE stores ADD COLUMN IF NOT EXISTS management_web_url TEXT",
    f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {URL_CHECK}",
    f"ALTER TABLE stores ADD CONSTRAINT {URL_CHECK} CHECK (management_web_url ~ '{URL_FORMAT}') NOT VALID",
    f"ALTER TABLE stores VALIDATE CONSTRAINT {URL_CHECK}",
    """
    CREATE TABLE IF NOT EXISTS cash_session_counts (
        id TEXT PRIMARY KEY,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        denomination INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        store_id TEXT NOT NULL DEFAULT NULLIF(current_setting('app.store_id', true), ''),
        cash_session_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        remark TEXT,
        CONSTRAINT check_cash_session_counts_kind_value CHECK (kind IN ('note', 'coin')),
        CONSTRAINT check_cash_session_counts_denomination_range CHECK (denomination > 0),
        CONSTRAINT check_cash_session_counts_quantity_range CHECK (quantity BETWEEN 0 AND 100000),
        CONSTRAINT check_cash_session_counts_remark_length CHECK (char_length(remark) <= 100),
        CONSTRAINT unique_cash_session_counts_cash_session_id_kind_denomination UNIQUE (cash_session_id, kind, denomination)
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_cash_session_counts_on_store_id ON cash_session_counts (store_id)",
    """
    DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cash_session_counts_cash_session_id_cash_sessions') THEN
            ALTER TABLE cash_session_counts ADD CONSTRAINT fk_cash_session_counts_cash_session_id_cash_sessions FOREIGN KEY (cash_session_id) REFERENCES cash_sessions (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cash_session_counts_store_id_stores') THEN
            ALTER TABLE cash_session_counts ADD CONSTRAINT fk_cash_session_counts_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
    END $$
    """,
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON cash_session_counts TO {ROLE}",
    "ALTER TABLE cash_session_counts ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON cash_session_counts",
    f"CREATE POLICY store_isolation ON cash_session_counts TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
    f"ALTER TABLE operator_events DROP CONSTRAINT IF EXISTS {ACTION_CHECK}",
    _action_check((*ACTIONS, "module", "management_url")),
    f"ALTER TABLE operator_events VALIDATE CONSTRAINT {ACTION_CHECK}",
)


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute(f"ALTER TABLE operator_events DROP CONSTRAINT IF EXISTS {ACTION_CHECK}")
    # Catatan saklar fitur yang sudah ada tidak pernah dihapus, jadi batasan lama dipasang tanpa validasi ulang.
    op.execute(_action_check(ACTIONS))
    op.execute("DROP TABLE IF EXISTS cash_session_counts")
    op.execute("ALTER TABLE stores DROP COLUMN IF EXISTS management_web_url")
    op.execute("ALTER TABLE stores DROP COLUMN IF EXISTS modules")
