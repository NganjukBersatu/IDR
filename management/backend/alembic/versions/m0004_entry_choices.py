"""Pilihan masuk yang menunggu jawaban: tiket sudah ditukar, identitas kasirnya baru, dan peramban sedang masuk dengan akun lain.

Hasil penukaran disimpan dua menit, hanya hash tokennya yang disimpan, dan hanya akun yang sedang masuk itu yang bisa menjawabnya.

Revision ID: m0004_entry_choices
Revises: m0101_operations
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0004_entry_choices"
down_revision: str | None = "m0101_operations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
CREATE TABLE IF NOT EXISTS entry_choices (
  id text PRIMARY KEY,
  account_id uuid NOT NULL,
  expires_at timestamptz NOT NULL,
  entry jsonb NOT NULL,
  CONSTRAINT check_entry_choices_id_length CHECK (char_length(id) = 64),
  CONSTRAINT check_entry_choices_entry_size CHECK (pg_column_size(entry) <= 65536)
);
CREATE INDEX IF NOT EXISTS index_entry_choices_on_account_id ON entry_choices (account_id);
CREATE INDEX IF NOT EXISTS index_entry_choices_on_expires_at ON entry_choices (expires_at);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_entry_choices_account_id_accounts') THEN
    ALTER TABLE entry_choices ADD CONSTRAINT fk_entry_choices_account_id_accounts FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE CASCADE;
  END IF;
END $$;
GRANT SELECT, INSERT, DELETE ON entry_choices TO mgmt_runtime;
ALTER TABLE entry_choices ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS entry_choices_own ON entry_choices;
CREATE POLICY entry_choices_own ON entry_choices USING (account_id = mgmt_account()) WITH CHECK (account_id = mgmt_account());
"""


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("DROP TABLE IF EXISTS entry_choices")
