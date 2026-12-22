"""Akun tujuan setiap metode bayar kasir yang dipilih owner; tanpa baris, jurnal harian memakai bawaan (tunai ke laci, selainnya ke bank).

Revision ID: m0006_payment_accounts
Revises: m0005_stock_valuation
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0006_payment_accounts"
down_revision: str | None = "m0005_stock_valuation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
CREATE TABLE IF NOT EXISTS payment_method_accounts (
  business_id uuid NOT NULL,
  payment_method_id uuid NOT NULL,
  account_id uuid NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT pk_payment_method_accounts PRIMARY KEY (business_id, payment_method_id)
);
CREATE INDEX IF NOT EXISTS index_payment_method_accounts_on_business_id_account_id ON payment_method_accounts (business_id, account_id);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_payment_method_accounts_payment_method_id_pos_payment_methods') THEN
    ALTER TABLE payment_method_accounts ADD CONSTRAINT fk_payment_method_accounts_payment_method_id_pos_payment_methods
      FOREIGN KEY (business_id, payment_method_id) REFERENCES pos_payment_methods (business_id, id) ON DELETE CASCADE;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_payment_method_accounts_account_id_ledger_accounts') THEN
    ALTER TABLE payment_method_accounts ADD CONSTRAINT fk_payment_method_accounts_account_id_ledger_accounts
      FOREIGN KEY (business_id, account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT;
  END IF;
END $$;
GRANT SELECT, INSERT, UPDATE, DELETE ON payment_method_accounts TO mgmt_runtime;
ALTER TABLE payment_method_accounts ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS payment_method_accounts_tenant ON payment_method_accounts;
CREATE POLICY payment_method_accounts_tenant ON payment_method_accounts USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business());
"""


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("DROP TABLE IF EXISTS payment_method_accounts")
