"""logo struk per cabang

Revision ID: g7b9d1f3e56c
Revises: c5e7f9a1b3d5
Create Date: 2026-12-05 10:00:00.000000

Menambah jalur logo struk dan versinya di cafe_settings; keduanya bernilai bawaan konstan atau kosong, jadi tabel tidak ditulis ulang.
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'g7b9d1f3e56c'
down_revision: str | Sequence[str] | None = 'c5e7f9a1b3d5'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
PATH_CHECK = 'check_cafe_settings_receipt_logo_path_length'
VERSION_CHECK = 'check_cafe_settings_receipt_logo_version_range'
MAX_PATH_LENGTH = 300

ADD_COLUMNS = (
    "ALTER TABLE cafe_settings ADD COLUMN IF NOT EXISTS receipt_logo_path TEXT",
    "ALTER TABLE cafe_settings ADD COLUMN IF NOT EXISTS receipt_logo_version INTEGER NOT NULL DEFAULT 0",
)

CHECKS = (
    (PATH_CHECK, f'char_length(receipt_logo_path) <= {MAX_PATH_LENGTH}'),
    (VERSION_CHECK, 'receipt_logo_version >= 0'),
)


def _add_check(name: str, condition: str) -> str:
    """Dibuat NOT VALID lalu divalidasi terpisah, dan dilewati bila sudah ada supaya migrasi bisa diulang."""
    return f"""
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE connamespace = current_schema()::regnamespace AND conname = '{name}') THEN
        ALTER TABLE cafe_settings ADD CONSTRAINT {name} CHECK ({condition}) NOT VALID;
    END IF;
END $$;
"""


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for statement in ADD_COLUMNS:
        op.execute(statement)
    for name, condition in CHECKS:
        op.execute(_add_check(name, condition))
        op.execute(f'ALTER TABLE cafe_settings VALIDATE CONSTRAINT {name}')


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for name, _ in CHECKS:
        op.execute(f'ALTER TABLE cafe_settings DROP CONSTRAINT IF EXISTS {name}')
    op.execute('ALTER TABLE cafe_settings DROP COLUMN IF EXISTS receipt_logo_version')
    op.execute('ALTER TABLE cafe_settings DROP COLUMN IF EXISTS receipt_logo_path')
