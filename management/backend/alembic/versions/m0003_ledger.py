"""Buku besar: bagan akun, jurnal, baris jurnal, dan periode tutup buku.

Database menjaga tiga aturan pembukuan (rancangan 8.6): setiap jurnal seimbang (trigger yang ditunda sampai commit), jurnal tercatat tidak
bisa diubah atau dihapus (trigger dan hak role), dan satu dokumen sumber per revisi hanya punya satu jurnal (UNIQUE).

Revision ID: m0003_ledger
Revises: m0002_pos_mirror
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0003_ledger"
down_revision: str | None = "m0002_pos_mirror"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ledger_accounts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  parent_id uuid,
  origin_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  kind text NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  system_key text,
  origin_type text,
  CONSTRAINT check_ledger_accounts_kind_value CHECK (kind IN ('asset', 'liability', 'equity', 'income', 'cogs', 'expense')),
  CONSTRAINT check_ledger_accounts_code_format CHECK (code ~ '^[0-9]{1,3}(-[0-9]{1,4}){0,3}$'),
  CONSTRAINT check_ledger_accounts_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_ledger_accounts_system_key_format CHECK (system_key IS NULL OR system_key ~ '^[a-z][a-z_]{1,62}$'),
  CONSTRAINT check_ledger_accounts_origin_pair CHECK ((origin_type IS NULL) = (origin_id IS NULL)),
  CONSTRAINT check_ledger_accounts_origin_type_format CHECK (origin_type IS NULL OR origin_type ~ '^[a-z][a-z_]{1,39}$'),
  CONSTRAINT unique_ledger_accounts_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_ledger_accounts_business_code ON ledger_accounts (business_id, code);
CREATE UNIQUE INDEX IF NOT EXISTS unique_ledger_accounts_business_system_key ON ledger_accounts (business_id, system_key) WHERE system_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS unique_ledger_accounts_business_origin ON ledger_accounts (business_id, origin_type, origin_id) WHERE origin_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS index_ledger_accounts_on_business_id_and_parent_id ON ledger_accounts (business_id, parent_id);

-- Satu periode per bulan per usaha; ada barisnya dan closed_at terisi berarti bulan itu terkunci.
CREATE TABLE IF NOT EXISTS ledger_periods (
  business_id uuid NOT NULL,
  closed_by_account_id uuid,
  closed_at timestamptz,
  month_start date NOT NULL,
  CONSTRAINT pk_ledger_periods PRIMARY KEY (business_id, month_start),
  CONSTRAINT check_ledger_periods_month_start CHECK (extract(day FROM month_start) = 1),
  CONSTRAINT check_ledger_periods_closed_pair CHECK ((closed_at IS NULL) = (closed_by_account_id IS NULL))
);
CREATE INDEX IF NOT EXISTS index_ledger_periods_on_closed_by_account_id ON ledger_periods (closed_by_account_id);

CREATE TABLE IF NOT EXISTS journal_entries (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid,
  source_id uuid,
  reverses_entry_id uuid,
  created_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  entry_date date NOT NULL,
  original_date date,
  revision integer NOT NULL DEFAULT 1,
  source_type text NOT NULL,
  memo text NOT NULL DEFAULT '',
  content_hash text NOT NULL,
  CONSTRAINT check_journal_entries_source_type_format CHECK (source_type ~ '^[a-z][a-z_]{1,39}$'),
  CONSTRAINT check_journal_entries_memo_length CHECK (char_length(memo) <= 500),
  CONSTRAINT check_journal_entries_revision_positive CHECK (revision >= 1),
  CONSTRAINT check_journal_entries_content_hash_length CHECK (char_length(content_hash) = 64),
  CONSTRAINT unique_journal_entries_business_id_id UNIQUE (business_id, id)
);
-- Satu jurnal per (dokumen, revisi), dan satu jurnal balik per jurnal: wasit pengulangan dan balapan.
CREATE UNIQUE INDEX IF NOT EXISTS unique_journal_entries_source_revision ON journal_entries (business_id, source_type, source_id, revision) WHERE source_id IS NOT NULL AND reverses_entry_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS unique_journal_entries_reverses ON journal_entries (reverses_entry_id) WHERE reverses_entry_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS index_journal_entries_on_business_id_and_entry_date ON journal_entries (business_id, entry_date, id);
CREATE INDEX IF NOT EXISTS index_journal_entries_on_business_id_and_outlet_id ON journal_entries (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_journal_entries_on_created_by_account_id ON journal_entries (created_by_account_id);

CREATE TABLE IF NOT EXISTS journal_lines (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  entry_id uuid NOT NULL,
  account_id uuid NOT NULL,
  outlet_id uuid,
  party_id uuid,
  debit numeric(14,2) NOT NULL DEFAULT 0,
  credit numeric(14,2) NOT NULL DEFAULT 0,
  entry_date date NOT NULL,
  line_number smallint NOT NULL,
  -- Baris dengan nomor pasangan yang sama seimbang sendiri (debit = kredit); arus kas memakainya untuk memisahkan pasangan kas dari non-kas.
  pair_number smallint,
  party_type text,
  CONSTRAINT check_journal_lines_one_side CHECK ((debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)),
  CONSTRAINT check_journal_lines_party_pair CHECK ((party_type IS NULL) = (party_id IS NULL)),
  CONSTRAINT check_journal_lines_party_type_format CHECK (party_type IS NULL OR party_type ~ '^[a-z][a-z_]{1,39}$'),
  CONSTRAINT check_journal_lines_line_number_range CHECK (line_number BETWEEN 1 AND 500),
  CONSTRAINT check_journal_lines_pair_number_range CHECK (pair_number IS NULL OR pair_number BETWEEN 1 AND 500)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_journal_lines_entry_line ON journal_lines (entry_id, line_number);
-- Buku besar dan saldo per akun per periode: akun lalu tanggal.
CREATE INDEX IF NOT EXISTS index_journal_lines_on_business_id_account_id_entry_date ON journal_lines (business_id, account_id, entry_date, id);
CREATE INDEX IF NOT EXISTS index_journal_lines_on_account_id ON journal_lines (account_id);
CREATE INDEX IF NOT EXISTS index_journal_lines_on_business_id_and_outlet_id ON journal_lines (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_journal_lines_on_business_id_party_type_party_id ON journal_lines (business_id, party_type, party_id) WHERE party_id IS NOT NULL;

-- Hari yang jurnal hariannya harus disusun ulang karena data produk berubah (misalnya kategori pengeluaran); satu baris per hari yang menunggu.
CREATE TABLE IF NOT EXISTS ledger_recompute_requests (
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  requested_at timestamptz NOT NULL DEFAULT now(),
  business_day date NOT NULL,
  CONSTRAINT pk_ledger_recompute_requests PRIMARY KEY (business_id, outlet_id, business_day)
);
CREATE INDEX IF NOT EXISTS index_ledger_recompute_requests_on_business_id_requested_at ON ledger_recompute_requests (business_id, requested_at);

-- Diperiksa saat commit, setelah semua baris jurnal masuk: debit = kredit dan minimal dua baris.
CREATE OR REPLACE FUNCTION mgmt_journal_balanced() RETURNS trigger LANGUAGE plpgsql AS $f$
DECLARE
  checked uuid;
  total_debit numeric;
  total_credit numeric;
  line_count integer;
BEGIN
  -- IF, bukan CASE: PL/pgSQL memeriksa semua kolom yang disebut CASE, dan baris journal_entries tidak punya entry_id.
  IF TG_TABLE_NAME = 'journal_entries' THEN
    checked := NEW.id;
  ELSE
    checked := NEW.entry_id;
  END IF;
  SELECT coalesce(sum(debit), 0), coalesce(sum(credit), 0), count(*) INTO total_debit, total_credit, line_count
    FROM journal_lines WHERE entry_id = checked;
  IF line_count < 2 OR total_debit <> total_credit THEN
    RAISE EXCEPTION 'journal % unbalanced: % lines, debit %, credit %', checked, line_count, total_debit, total_credit
      USING ERRCODE = 'check_violation', CONSTRAINT = 'check_journal_entries_balanced';
  END IF;
  RETURN NULL;
END $f$;

CREATE OR REPLACE FUNCTION mgmt_journal_immutable() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
  RAISE EXCEPTION 'journal rows are immutable; post a reversal instead' USING ERRCODE = 'insufficient_privilege';
END $f$;

DROP TRIGGER IF EXISTS journal_entries_balanced ON journal_entries;
CREATE CONSTRAINT TRIGGER journal_entries_balanced AFTER INSERT ON journal_entries DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION mgmt_journal_balanced();
DROP TRIGGER IF EXISTS journal_lines_balanced ON journal_lines;
CREATE CONSTRAINT TRIGGER journal_lines_balanced AFTER INSERT ON journal_lines DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION mgmt_journal_balanced();
DROP TRIGGER IF EXISTS journal_entries_immutable ON journal_entries;
CREATE TRIGGER journal_entries_immutable BEFORE UPDATE OR DELETE ON journal_entries FOR EACH ROW EXECUTE FUNCTION mgmt_journal_immutable();
DROP TRIGGER IF EXISTS journal_lines_immutable ON journal_lines;
CREATE TRIGGER journal_lines_immutable BEFORE UPDATE OR DELETE ON journal_lines FOR EACH ROW EXECUTE FUNCTION mgmt_journal_immutable();
"""

BUSINESS = "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"
OUTLET = "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"
FOREIGN_KEYS = (
    ("ledger_accounts", "fk_ledger_accounts_business_id_businesses", BUSINESS),
    ("ledger_accounts", "fk_ledger_accounts_parent_id_ledger_accounts", "FOREIGN KEY (business_id, parent_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("ledger_periods", "fk_ledger_periods_business_id_businesses", BUSINESS),
    ("ledger_periods", "fk_ledger_periods_closed_by_account_id_accounts", "FOREIGN KEY (closed_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("journal_entries", "fk_journal_entries_business_id_businesses", BUSINESS),
    ("journal_entries", "fk_journal_entries_outlet_id_business_outlets", OUTLET),
    ("journal_entries", "fk_journal_entries_reverses_entry_id_journal_entries", "FOREIGN KEY (business_id, reverses_entry_id) REFERENCES journal_entries (business_id, id) ON DELETE RESTRICT"),
    ("journal_entries", "fk_journal_entries_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("journal_lines", "fk_journal_lines_entry_id_journal_entries", "FOREIGN KEY (business_id, entry_id) REFERENCES journal_entries (business_id, id) ON DELETE RESTRICT"),
    ("journal_lines", "fk_journal_lines_account_id_ledger_accounts", "FOREIGN KEY (business_id, account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("journal_lines", "fk_journal_lines_outlet_id_business_outlets", OUTLET),
    ("ledger_recompute_requests", "fk_ledger_recompute_requests_outlet_id_business_outlets", OUTLET),
)

TABLES = ("ledger_accounts", "ledger_periods", "journal_entries", "journal_lines", "ledger_recompute_requests")
GRANTS = {
    "ledger_accounts": "SELECT, INSERT, UPDATE",
    "ledger_periods": "SELECT, INSERT, UPDATE",
    # Jurnal hanya ditambah; ubah dan hapus ditolak hak role sekaligus trigger.
    "journal_entries": "SELECT, INSERT",
    "journal_lines": "SELECT, INSERT",
    "ledger_recompute_requests": "SELECT, INSERT, DELETE",
}


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)
    for table, name, definition in FOREIGN_KEYS:
        op.execute(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN ALTER TABLE {table} ADD CONSTRAINT {name} {definition}; END IF; END $$;")
    for table in TABLES:
        op.execute(f"GRANT {GRANTS[table]} ON {table} TO mgmt_runtime")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant ON {table}")
        op.execute(f"CREATE POLICY {table}_tenant ON {table} USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business())")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(
        "DROP TABLE IF EXISTS ledger_recompute_requests, journal_lines, journal_entries, ledger_periods, ledger_accounts CASCADE;"
        "DROP FUNCTION IF EXISTS mgmt_journal_balanced(), mgmt_journal_immutable();"
    )
