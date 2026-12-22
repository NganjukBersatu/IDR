"""Pengeluaran operasional dan panduan halaman, dipisah dari m0101_operations karena berkas itu sudah berjalan di produksi.

Revision ID: m0011_expenses_and_guides
Revises: m0010_business_brand
Create Date: 2026-12-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0011_expenses_and_guides"
down_revision: str | None = "m0010_business_brand"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
-- Pengeluaran operasional yang dibayar langsung dari kas atau rekening: debit akun kategori (atau Beban Operasional Lainnya), kredit akun kas.
CREATE TABLE IF NOT EXISTS operating_expenses (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  category_id uuid,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  spent_on date NOT NULL,
  amount numeric(14,2) NOT NULL,
  description text NOT NULL,
  CONSTRAINT check_operating_expenses_amount_positive CHECK (amount > 0),
  CONSTRAINT check_operating_expenses_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_operating_expenses_description_length CHECK (char_length(description) BETWEEN 1 AND 200),
  CONSTRAINT unique_operating_expenses_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_business_id_and_spent_on ON operating_expenses (business_id, spent_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_business_id_and_outlet_id ON operating_expenses (business_id, outlet_id, spent_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_business_id_and_cash_account_id ON operating_expenses (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_business_id_and_category_id ON operating_expenses (business_id, category_id);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_created_by_account_id ON operating_expenses (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_operating_expenses_on_voided_by_account_id ON operating_expenses (voided_by_account_id);


-- Panduan halaman yang disunting anggota usaha; halaman tanpa baris memakai panduan bawaan di web.
CREATE TABLE IF NOT EXISTS page_guides (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  updated_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  page_key text NOT NULL,
  body text NOT NULL,
  CONSTRAINT check_page_guides_page_key_length CHECK (char_length(page_key) BETWEEN 1 AND 80),
  CONSTRAINT check_page_guides_body_length CHECK (char_length(body) BETWEEN 1 AND 4000),
  CONSTRAINT check_page_guides_version_positive CHECK (version >= 1)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_page_guides_business_id_page_key ON page_guides (business_id, page_key);
CREATE INDEX IF NOT EXISTS index_page_guides_on_updated_by_account_id ON page_guides (updated_by_account_id);
"""

FOREIGN_KEYS = (
    ("operating_expenses", "fk_operating_expenses_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("operating_expenses", "fk_operating_expenses_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("operating_expenses", "fk_operating_expenses_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("operating_expenses", "fk_operating_expenses_category_id_expense_categories", "FOREIGN KEY (business_id, category_id) REFERENCES expense_categories (business_id, id) ON DELETE RESTRICT"),
    ("operating_expenses", "fk_operating_expenses_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("operating_expenses", "fk_operating_expenses_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("page_guides", "fk_page_guides_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("page_guides", "fk_page_guides_updated_by_account_id_accounts", "FOREIGN KEY (updated_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
)

GRANTS = {
    "operating_expenses": "SELECT, INSERT, UPDATE",
    "page_guides": "SELECT, INSERT, UPDATE, DELETE",
}


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)
    for table, name, definition in FOREIGN_KEYS:
        op.execute(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN ALTER TABLE {table} ADD CONSTRAINT {name} {definition}; END IF; END $$;")
    for table, grant in GRANTS.items():
        op.execute(f"GRANT {grant} ON {table} TO mgmt_runtime")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant ON {table}")
        op.execute(f"CREATE POLICY {table}_tenant ON {table} USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business())")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("DROP TABLE IF EXISTS page_guides, operating_expenses")
