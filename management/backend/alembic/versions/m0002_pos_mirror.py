"""Cermin data POS: hasil tarikan berkala per usaha, hanya ditulis penarik data, dibaca modul lain.

ID dari POS disimpan di kolom *_external_id (bukan foreign key). Baris yang hilang dari POS diberi deleted_at, tidak dihapus, supaya
jurnal dan slip yang sudah memakainya tetap bisa dirunut. Setiap tabel tersaring business_id lewat RLS.

Revision ID: m0002_pos_mirror
Revises: m0001_foundation
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0002_pos_mirror"
down_revision: str | None = "m0001_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"
EXTERNAL = "CHECK (char_length({column}) BETWEEN 1 AND 64)"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS pos_users (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  store_link_id uuid NOT NULL,
  outlet_id uuid,
  synced_at timestamptz NOT NULL DEFAULT now(),
  joined_on date,
  active boolean NOT NULL,
  management_access boolean NOT NULL DEFAULT false,
  pos_user_external_id text NOT NULL,
  name text NOT NULL,
  CONSTRAINT check_pos_users_external_length {EXTERNAL.format(column="pos_user_external_id")},
  CONSTRAINT check_pos_users_name_length CHECK (char_length(name) BETWEEN 1 AND 255),
  CONSTRAINT unique_pos_users_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_users_link_external ON pos_users (store_link_id, pos_user_external_id);
CREATE INDEX IF NOT EXISTS index_pos_users_on_business_id_and_outlet_id ON pos_users (business_id, outlet_id);

CREATE TABLE IF NOT EXISTS pos_payment_methods (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  fee_percent numeric(6,3) NOT NULL,
  active boolean NOT NULL,
  pos_payment_method_external_id text NOT NULL,
  code text NOT NULL,
  label text NOT NULL,
  CONSTRAINT check_pos_payment_methods_external_length {EXTERNAL.format(column="pos_payment_method_external_id")},
  CONSTRAINT check_pos_payment_methods_code_length CHECK (char_length(code) BETWEEN 1 AND 16),
  CONSTRAINT check_pos_payment_methods_label_length CHECK (char_length(label) BETWEEN 1 AND 40),
  CONSTRAINT check_pos_payment_methods_fee_range CHECK (fee_percent >= 0 AND fee_percent <= 100),
  CONSTRAINT unique_pos_payment_methods_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_payment_methods_outlet_external ON pos_payment_methods (outlet_id, pos_payment_method_external_id);
CREATE INDEX IF NOT EXISTS index_pos_payment_methods_on_business_id_and_outlet_id ON pos_payment_methods (business_id, outlet_id);

CREATE TABLE IF NOT EXISTS pos_expenses (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  spent_at timestamptz NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  amount numeric(14,2) NOT NULL,
  business_day date NOT NULL,
  pos_expense_external_id text NOT NULL,
  item_name text NOT NULL,
  -- Diisi penarik dengan app.core.text_policy.folded(item_name); lipatan Python (NFC + casefold) tidak sama dengan lower() SQL.
  item_name_folded text NOT NULL,
  fund_source text NOT NULL,
  ingredient_external_id text,
  routine_item_external_id text,
  CONSTRAINT check_pos_expenses_external_length {EXTERNAL.format(column="pos_expense_external_id")},
  CONSTRAINT check_pos_expenses_item_name_length CHECK (char_length(item_name) BETWEEN 1 AND 255),
  CONSTRAINT check_pos_expenses_item_name_folded_length CHECK (char_length(item_name_folded) BETWEEN 1 AND 255),
  CONSTRAINT check_pos_expenses_fund_source_value CHECK (fund_source IN ('kas_laci', 'uang_belanja', 'dana_lain')),
  CONSTRAINT check_pos_expenses_amount_positive CHECK (amount >= 0),
  CONSTRAINT check_pos_expenses_ingredient_length CHECK (ingredient_external_id IS NULL OR char_length(ingredient_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_pos_expenses_routine_length CHECK (routine_item_external_id IS NULL OR char_length(routine_item_external_id) BETWEEN 1 AND 64),
  CONSTRAINT unique_pos_expenses_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_expenses_outlet_external ON pos_expenses (outlet_id, pos_expense_external_id);
CREATE INDEX IF NOT EXISTS index_pos_expenses_on_business_id_and_business_day ON pos_expenses (business_id, business_day, id);
CREATE INDEX IF NOT EXISTS index_pos_expenses_on_business_id_and_item_name_folded ON pos_expenses (business_id, item_name_folded);

CREATE TABLE IF NOT EXISTS pos_attendance (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  pos_user_id uuid NOT NULL,
  clock_in_at timestamptz,
  clock_out_at timestamptz,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  work_date date NOT NULL,
  -- Menit terlambat dan dendanya dihitung kasir menurut setelan cabang; Management hanya memakainya.
  late_penalty numeric(14,2) NOT NULL DEFAULT 0,
  late_minutes integer NOT NULL DEFAULT 0,
  pos_attendance_external_id text NOT NULL,
  status text NOT NULL,
  shift_code_external_id text,
  schedule_external_id text,
  CONSTRAINT check_pos_attendance_external_length {EXTERNAL.format(column="pos_attendance_external_id")},
  CONSTRAINT check_pos_attendance_late_non_negative CHECK (late_minutes >= 0 AND late_penalty >= 0),
  CONSTRAINT check_pos_attendance_status_value CHECK (status IN ('hadir', 'telat', 'izin', 'sakit', 'alfa')),
  CONSTRAINT check_pos_attendance_shift_length CHECK (shift_code_external_id IS NULL OR char_length(shift_code_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_pos_attendance_schedule_length CHECK (schedule_external_id IS NULL OR char_length(schedule_external_id) BETWEEN 1 AND 64),
  CONSTRAINT unique_pos_attendance_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_attendance_outlet_external ON pos_attendance (outlet_id, pos_attendance_external_id);
CREATE INDEX IF NOT EXISTS index_pos_attendance_on_pos_user_id_and_work_date ON pos_attendance (pos_user_id, work_date);
CREATE INDEX IF NOT EXISTS index_pos_attendance_on_business_id_and_work_date ON pos_attendance (business_id, work_date, id);

CREATE TABLE IF NOT EXISTS pos_overtime (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  pos_user_id uuid NOT NULL,
  start_at timestamptz NOT NULL,
  end_at timestamptz,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  work_date date NOT NULL,
  pos_overtime_external_id text NOT NULL,
  CONSTRAINT check_pos_overtime_external_length {EXTERNAL.format(column="pos_overtime_external_id")},
  CONSTRAINT check_pos_overtime_end_after_start CHECK (end_at IS NULL OR end_at >= start_at),
  CONSTRAINT unique_pos_overtime_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_overtime_outlet_external ON pos_overtime (outlet_id, pos_overtime_external_id);
CREATE INDEX IF NOT EXISTS index_pos_overtime_on_pos_user_id_and_work_date ON pos_overtime (pos_user_id, work_date);
CREATE INDEX IF NOT EXISTS index_pos_overtime_on_business_id_and_work_date ON pos_overtime (business_id, work_date, id);

CREATE TABLE IF NOT EXISTS pos_leaves (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  pos_user_id uuid NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  start_on date NOT NULL,
  end_on date NOT NULL,
  pos_leave_external_id text NOT NULL,
  kind text NOT NULL,
  status text NOT NULL,
  CONSTRAINT check_pos_leaves_external_length {EXTERNAL.format(column="pos_leave_external_id")},
  CONSTRAINT check_pos_leaves_kind_value CHECK (kind IN ('izin', 'sakit')),
  CONSTRAINT check_pos_leaves_status_value CHECK (status IN ('menunggu', 'disetujui', 'ditolak')),
  CONSTRAINT check_pos_leaves_range CHECK (end_on >= start_on),
  CONSTRAINT unique_pos_leaves_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_leaves_user_external ON pos_leaves (pos_user_id, pos_leave_external_id);
CREATE INDEX IF NOT EXISTS index_pos_leaves_on_business_id_and_start_on ON pos_leaves (business_id, start_on, id);

CREATE TABLE IF NOT EXISTS pos_day_offs (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  pos_user_id uuid NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  day_off_on date NOT NULL,
  pos_day_off_external_id text NOT NULL,
  CONSTRAINT check_pos_day_offs_external_length {EXTERNAL.format(column="pos_day_off_external_id")},
  CONSTRAINT unique_pos_day_offs_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_day_offs_outlet_external ON pos_day_offs (outlet_id, pos_day_off_external_id);
CREATE INDEX IF NOT EXISTS index_pos_day_offs_on_pos_user_id_and_day_off_on ON pos_day_offs (pos_user_id, day_off_on);
CREATE INDEX IF NOT EXISTS index_pos_day_offs_on_business_id_and_day_off_on ON pos_day_offs (business_id, day_off_on, id);

-- Angka harian per cabang yang dihitung laporan POS; bahan jurnal ringkasan harian. Sidik berubah = angka hari itu berubah.
CREATE TABLE IF NOT EXISTS pos_daily_summaries (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  business_day date NOT NULL,
  fingerprint text NOT NULL,
  CONSTRAINT check_pos_daily_summaries_fingerprint_length CHECK (char_length(fingerprint) = 64),
  CONSTRAINT unique_pos_daily_summaries_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_daily_summaries_outlet_day ON pos_daily_summaries (outlet_id, business_day);
CREATE INDEX IF NOT EXISTS index_pos_daily_summaries_on_business_id_and_business_day ON pos_daily_summaries (business_id, business_day, id);

-- Satu angka per jenis (dan per rujukan POS bila jenisnya per metode bayar atau per kategori menu).
CREATE TABLE IF NOT EXISTS pos_daily_figures (
  summary_id uuid NOT NULL,
  business_id uuid NOT NULL,
  amount numeric(14,2) NOT NULL,
  figure text NOT NULL,
  ref_external_id text NOT NULL DEFAULT '',
  CONSTRAINT pk_pos_daily_figures PRIMARY KEY (summary_id, figure, ref_external_id),
  CONSTRAINT check_pos_daily_figures_figure_format CHECK (figure ~ '^[a-z][a-z_]{{1,39}}$'),
  CONSTRAINT check_pos_daily_figures_ref_length CHECK (char_length(ref_external_id) <= 64)
);
CREATE INDEX IF NOT EXISTS index_pos_daily_figures_on_business_id ON pos_daily_figures (business_id);

-- Penjualan tanpa pajak dan layanan (setelah diskon) dan modal beku POS per kategori menu per hari; perkiraan untuk laba per kelompok menu.
CREATE TABLE IF NOT EXISTS pos_category_daily (
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  sales numeric(14,2) NOT NULL,
  cost numeric(14,2) NOT NULL,
  qty integer NOT NULL,
  business_day date NOT NULL,
  -- Kosong berarti menu tanpa kategori atau menu yang sudah dihapus.
  category_external_id text NOT NULL,
  category_name text,
  CONSTRAINT pk_pos_category_daily PRIMARY KEY (business_id, outlet_id, business_day, category_external_id),
  CONSTRAINT check_pos_category_daily_category_length CHECK (char_length(category_external_id) <= 64),
  CONSTRAINT check_pos_category_daily_name_length CHECK (category_name IS NULL OR char_length(category_name) BETWEEN 1 AND 100)
);

-- Posisi penarik per tautan toko per aliran: hari terakhir yang sudah lengkap ditarik dan kegagalan terakhir.
CREATE TABLE IF NOT EXISTS pos_sync_states (
  store_link_id uuid NOT NULL,
  business_id uuid NOT NULL,
  last_success_at timestamptz,
  last_failure_at timestamptz,
  synced_through date,
  consecutive_failures integer NOT NULL DEFAULT 0,
  stream text NOT NULL,
  last_failure_code text,
  CONSTRAINT pk_pos_sync_states PRIMARY KEY (store_link_id, stream),
  CONSTRAINT check_pos_sync_states_stream_format CHECK (stream ~ '^[a-z][a-z_]{{1,39}}$'),
  CONSTRAINT check_pos_sync_states_failure_code_length CHECK (last_failure_code IS NULL OR char_length(last_failure_code) <= 63),
  CONSTRAINT check_pos_sync_states_failures_range CHECK (consecutive_failures >= 0)
);
CREATE INDEX IF NOT EXISTS index_pos_sync_states_on_business_id ON pos_sync_states (business_id);
"""

OUTLET = "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"
USER = "FOREIGN KEY (business_id, pos_user_id) REFERENCES pos_users (business_id, id) ON DELETE RESTRICT"
LINK = "FOREIGN KEY (business_id, store_link_id) REFERENCES store_links (business_id, id) ON DELETE RESTRICT"
BUSINESS = "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"

FOREIGN_KEYS = (
    ("pos_users", "fk_pos_users_business_id_businesses", BUSINESS),
    ("pos_users", "fk_pos_users_store_link_id_store_links", LINK),
    ("pos_users", "fk_pos_users_outlet_id_business_outlets", OUTLET),
    ("pos_payment_methods", "fk_pos_payment_methods_outlet_id_business_outlets", OUTLET),
    ("pos_expenses", "fk_pos_expenses_outlet_id_business_outlets", OUTLET),
    ("pos_attendance", "fk_pos_attendance_outlet_id_business_outlets", OUTLET),
    ("pos_attendance", "fk_pos_attendance_pos_user_id_pos_users", USER),
    ("pos_overtime", "fk_pos_overtime_outlet_id_business_outlets", OUTLET),
    ("pos_overtime", "fk_pos_overtime_pos_user_id_pos_users", USER),
    ("pos_leaves", "fk_pos_leaves_pos_user_id_pos_users", USER),
    ("pos_day_offs", "fk_pos_day_offs_outlet_id_business_outlets", OUTLET),
    ("pos_day_offs", "fk_pos_day_offs_pos_user_id_pos_users", USER),
    ("pos_daily_summaries", "fk_pos_daily_summaries_outlet_id_business_outlets", OUTLET),
    ("pos_daily_figures", "fk_pos_daily_figures_summary_id_pos_daily_summaries", "FOREIGN KEY (business_id, summary_id) REFERENCES pos_daily_summaries (business_id, id) ON DELETE CASCADE"),
    ("pos_category_daily", "fk_pos_category_daily_outlet_id_business_outlets", OUTLET),
    ("pos_sync_states", "fk_pos_sync_states_store_link_id_store_links", LINK),
)

TABLES = (
    "pos_users",
    "pos_payment_methods",
    "pos_expenses",
    "pos_attendance",
    "pos_overtime",
    "pos_leaves",
    "pos_day_offs",
    "pos_daily_summaries",
    "pos_daily_figures",
    "pos_category_daily",
    "pos_sync_states",
)


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)
    for table, name, definition in FOREIGN_KEYS:
        op.execute(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN ALTER TABLE {table} ADD CONSTRAINT {name} {definition}; END IF; END $$;")
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO mgmt_runtime")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant ON {table}")
        op.execute(f"CREATE POLICY {table}_tenant ON {table} USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business())")


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(f"DROP TABLE IF EXISTS {', '.join(reversed(TABLES))} CASCADE")
