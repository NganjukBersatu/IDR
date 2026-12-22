"""operator: catatan setiap tindakan operator platform pada toko (siapa, kapan, apa)

Revision ID: a2c4e6f8b0d1
Revises: f3b5d7a9c1e4
Create Date: 2026-11-30 17:00:00.000000

Ditulis scripts/manage_stores.py di transaksi yang sama dengan perubahannya, sehingga tidak ada perubahan toko tanpa catatan.
Tabel sistem: aplikasi tidak punya hak apa pun atasnya, dan baris tidak pernah diubah atau dihapus oleh alat operator.
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a2c4e6f8b0d1'
down_revision: str | Sequence[str] | None = 'f3b5d7a9c1e4'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
ROLE = "app_runtime"

CREATE_EVENTS = """
CREATE TABLE IF NOT EXISTS operator_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    operator TEXT NOT NULL,
    action TEXT NOT NULL,
    store_id TEXT,
    detail TEXT NOT NULL,
    CONSTRAINT fk_operator_events_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE RESTRICT,
    CONSTRAINT check_operator_events_operator_length CHECK (char_length(operator) BETWEEN 1 AND 100),
    CONSTRAINT check_operator_events_action_value CHECK (action IN ('create', 'attach_host', 'detach_host', 'suspend', 'activate')),
    CONSTRAINT check_operator_events_detail_length CHECK (char_length(detail) BETWEEN 1 AND 500)
)
"""
STORE_INDEX = "CREATE INDEX IF NOT EXISTS index_operator_events_on_store_id_and_created_at ON operator_events (store_id, created_at)"


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute(CREATE_EVENTS)
    op.execute(STORE_INDEX)
    op.execute(f"REVOKE ALL ON operator_events FROM {ROLE}")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("DROP TABLE IF EXISTS operator_events")
