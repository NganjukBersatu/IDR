"""tiket masuk Management, tanda toko yang sudah diaktifkan di Management, dan persentase pajak per baris pesanan

Revision ID: h8c0e2a4f67d
Revises: g7b9d1f3e56c
Create Date: 2026-12-06 10:00:00.000000

Hanya hash tiket yang disimpan. Tiket dibuat web admin lalu ditukar Management lewat jalur internal dalam satu menit; tiket yang sudah
dipakai atau kedaluwarsa dibersihkan saat pengguna yang sama meminta tiket berikutnya, jadi tabel ini tetap kecil.
management_links mencatat toko yang diaktifkan pengguna berizin; hanya toko itu yang datanya boleh dibaca layanan Management.
stores.management_enabled adalah saklar operator: hanya toko yang dinyalakan operator yang melihat tombol, izin, dan jalur Management;
toko lain (misalnya klien yang hanya memakai kasir) tidak tersentuh. Bawaannya mati, dan operator menyalakannya per toko.
order_items menyimpan persentase pajak dan layanan yang dipakai saat harga baris ditetapkan, supaya pajak yang dipungut bisa
dihitung walau setelan berubah kemudian; NULL berarti baris dari sebelum kolom ini ada.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "h8c0e2a4f67d"
down_revision: str | Sequence[str] | None = "g7b9d1f3e56c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '60s'")
ROLE = "app_runtime"
OWN_STORE = "store_id = current_setting('app.store_id', true)"
ACTION_CHECK = "check_operator_events_action_value"
ACTIONS = ("create", "attach_host", "detach_host", "suspend", "activate", "recolor", "recaption")


def _action_check(actions: tuple[str, ...]) -> str:
    allowed = ", ".join(f"'{action}'" for action in actions)
    return f"ALTER TABLE operator_events ADD CONSTRAINT {ACTION_CHECK} CHECK (action IN ({allowed})) NOT VALID"


STATEMENTS = (
    "ALTER TABLE order_items ADD COLUMN IF NOT EXISTS tax_percent NUMERIC(5,2)",
    "ALTER TABLE order_items ADD COLUMN IF NOT EXISTS service_percent NUMERIC(5,2)",
    """
    CREATE TABLE IF NOT EXISTS management_tickets (
        id TEXT PRIMARY KEY,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL,
        used_at TIMESTAMPTZ,
        store_id TEXT NOT NULL DEFAULT NULLIF(current_setting('app.store_id', true), ''),
        user_id TEXT NOT NULL,
        CONSTRAINT check_management_tickets_id_length CHECK (char_length(id) = 64)
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_management_tickets_on_user_id ON management_tickets (user_id)",
    "CREATE INDEX IF NOT EXISTS index_management_tickets_on_store_id ON management_tickets (store_id)",
    """
    DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_management_tickets_user_id_users') THEN
            ALTER TABLE management_tickets ADD CONSTRAINT fk_management_tickets_user_id_users FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_management_tickets_store_id_stores') THEN
            ALTER TABLE management_tickets ADD CONSTRAINT fk_management_tickets_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
    END $$
    """,
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON management_tickets TO {ROLE}",
    "ALTER TABLE management_tickets ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON management_tickets",
    f"CREATE POLICY store_isolation ON management_tickets TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
    """
    CREATE TABLE IF NOT EXISTS management_links (
        store_id TEXT PRIMARY KEY DEFAULT NULLIF(current_setting('app.store_id', true), ''),
        linked_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        linked_by_id TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_management_links_on_linked_by_id ON management_links (linked_by_id)",
    """
    DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_management_links_store_id_stores') THEN
            ALTER TABLE management_links ADD CONSTRAINT fk_management_links_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_management_links_linked_by_id_users') THEN
            ALTER TABLE management_links ADD CONSTRAINT fk_management_links_linked_by_id_users FOREIGN KEY (linked_by_id) REFERENCES users (id) ON DELETE SET NULL;
        END IF;
    END $$
    """,
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON management_links TO {ROLE}",
    "ALTER TABLE management_links ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON management_links",
    f"CREATE POLICY store_isolation ON management_links TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
    "ALTER TABLE stores ADD COLUMN IF NOT EXISTS management_enabled BOOLEAN NOT NULL DEFAULT false",
    f"ALTER TABLE operator_events DROP CONSTRAINT IF EXISTS {ACTION_CHECK}",
    _action_check((*ACTIONS, "management")),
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
    # Catatan management yang sudah ada tidak pernah dihapus, jadi batasan lama dipasang tanpa validasi ulang.
    op.execute(_action_check(ACTIONS))
    op.execute("ALTER TABLE stores DROP COLUMN IF EXISTS management_enabled")
    op.execute("ALTER TABLE order_items DROP COLUMN IF EXISTS service_percent")
    op.execute("ALTER TABLE order_items DROP COLUMN IF EXISTS tax_percent")
    op.execute("DROP TABLE IF EXISTS management_links")
    op.execute("DROP TABLE IF EXISTS management_tickets")
