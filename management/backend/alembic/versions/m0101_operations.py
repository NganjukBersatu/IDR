"""Operasional: kunci idempotensi, pemasok, kategori pengeluaran, tagihan dan pembelian tempo beserta pembayarannya, penerimaan lain.

Modal dan aset: setoran modal dan prive, saldo awal, pinjaman beserta cicilannya, aset tetap dan penyusutannya, setoran pajak penjualan.

Penggajian: karyawan, tarif gaji, komponen gaji, aturan hitung gaji, hari libur, serta penyusunan dan pembayaran gaji.

Tabel berikutnya dari modul operasional digabung ke berkas ini selama belum dijalankan di produksi.

Revision ID: m0101_operations
Revises: m0003_ledger
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0101_operations"
down_revision: str | None = "m0003_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
-- Jawaban tersimpan untuk kiriman yang diulang dengan kunci sama; berlaku 24 jam, lalu kuncinya boleh dipakai ulang.
CREATE TABLE IF NOT EXISTS idempotency_keys (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '24 hours',
  idempotency_key text NOT NULL,
  request_hash text NOT NULL,
  response_body jsonb,
  CONSTRAINT check_idempotency_keys_key_format CHECK (idempotency_key ~ '^[A-Za-z0-9_-]{16,255}$'),
  CONSTRAINT check_idempotency_keys_request_hash_length CHECK (char_length(request_hash) = 64),
  CONSTRAINT check_idempotency_keys_response_body_size CHECK (response_body IS NULL OR pg_column_size(response_body) <= 65536)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_idempotency_keys_business_id_idempotency_key ON idempotency_keys (business_id, idempotency_key);
CREATE INDEX IF NOT EXISTS index_idempotency_keys_on_account_id ON idempotency_keys (account_id);
-- Untuk job pembersih kunci kedaluwarsa.
CREATE INDEX IF NOT EXISTS index_idempotency_keys_on_expires_at ON idempotency_keys (expires_at);

-- outlet_id kosong berarti pemasok dipakai semua cabang usaha.
CREATE TABLE IF NOT EXISTS suppliers (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  name_folded text NOT NULL,
  phone text,
  note text,
  CONSTRAINT check_suppliers_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_suppliers_name_folded_length CHECK (char_length(name_folded) BETWEEN 1 AND 240),
  CONSTRAINT check_suppliers_phone_length CHECK (phone IS NULL OR char_length(phone) BETWEEN 5 AND 30),
  CONSTRAINT check_suppliers_note_length CHECK (note IS NULL OR char_length(note) BETWEEN 1 AND 500),
  CONSTRAINT check_suppliers_version_positive CHECK (version >= 1),
  CONSTRAINT unique_suppliers_business_id_id UNIQUE (business_id, id)
);
-- Daftar diurutkan menurut nama lipat lalu id (keyset), termasuk daftar arsip.
CREATE INDEX IF NOT EXISTS index_suppliers_on_business_id_and_name_folded ON suppliers (business_id, name_folded, id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_suppliers_business_id_name_folded_active ON suppliers (business_id, name_folded) WHERE archived_at IS NULL;
CREATE INDEX IF NOT EXISTS index_suppliers_on_business_id_and_outlet_id ON suppliers (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_suppliers_on_created_by_account_id ON suppliers (created_by_account_id);

-- Kategori buatan owner; setiap kategori punya akun beban sendiri di bagan akun.
CREATE TABLE IF NOT EXISTS expense_categories (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  ledger_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  name_folded text NOT NULL,
  CONSTRAINT check_expense_categories_name_length CHECK (char_length(name) BETWEEN 1 AND 60),
  CONSTRAINT check_expense_categories_name_folded_length CHECK (char_length(name_folded) BETWEEN 1 AND 120),
  CONSTRAINT check_expense_categories_version_positive CHECK (version >= 1),
  CONSTRAINT unique_expense_categories_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_expense_categories_on_business_id_and_name_folded ON expense_categories (business_id, name_folded, id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_expense_categories_business_id_name_folded_active ON expense_categories (business_id, name_folded) WHERE archived_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS unique_expense_categories_business_id_ledger_account_id ON expense_categories (business_id, ledger_account_id);
CREATE INDEX IF NOT EXISTS index_expense_categories_on_created_by_account_id ON expense_categories (created_by_account_id);

-- Nama barang yang pernah dikategorikan: pengeluaran berikutnya dengan nama sama ikut kategorinya.
CREATE TABLE IF NOT EXISTS expense_category_rules (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  category_id uuid NOT NULL,
  updated_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  item_name_folded text NOT NULL,
  CONSTRAINT check_expense_category_rules_item_name_folded_length CHECK (char_length(item_name_folded) BETWEEN 1 AND 510)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_expense_category_rules_business_id_item_name_folded ON expense_category_rules (business_id, item_name_folded);
CREATE INDEX IF NOT EXISTS index_expense_category_rules_on_business_id_and_category_id ON expense_category_rules (business_id, category_id);
CREATE INDEX IF NOT EXISTS index_expense_category_rules_on_updated_by_account_id ON expense_category_rules (updated_by_account_id);

-- Pilihan owner untuk satu pengeluaran kasir; mengalahkan aturan nama.
CREATE TABLE IF NOT EXISTS expense_classifications (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  pos_expense_id uuid NOT NULL,
  category_id uuid,
  supplier_id uuid,
  -- Pengeluaran kasir yang melunasi tagihan atau hutang; jurnalnya ke akun hutang, bukan beban.
  payable_id uuid,
  classified_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  CONSTRAINT check_expense_classifications_version_positive CHECK (version >= 1),
  CONSTRAINT check_expense_classifications_target_one CHECK (num_nonnulls(category_id, payable_id) = 1)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_expense_classifications_business_id_pos_expense_id ON expense_classifications (business_id, pos_expense_id);
CREATE INDEX IF NOT EXISTS index_expense_classifications_on_business_id_and_category_id ON expense_classifications (business_id, category_id);
CREATE INDEX IF NOT EXISTS index_expense_classifications_on_business_id_and_supplier_id ON expense_classifications (business_id, supplier_id);
CREATE INDEX IF NOT EXISTS index_expense_classifications_on_classified_by_account_id ON expense_classifications (classified_by_account_id);
CREATE INDEX IF NOT EXISTS index_expense_classifications_on_business_id_and_payable_id ON expense_classifications (business_id, payable_id);

-- Tagihan (bill: beban lawan Utang Biaya) dan pembelian tempo (purchase: barang stok lawan Hutang Usaha); sisa = amount - pembayaran aktif.
CREATE TABLE IF NOT EXISTS payables (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  supplier_id uuid,
  category_id uuid,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  document_date date NOT NULL,
  due_date date,
  amount numeric(14,2) NOT NULL,
  revision integer NOT NULL DEFAULT 1,
  version integer NOT NULL DEFAULT 1,
  kind text NOT NULL,
  item_kind text NOT NULL,
  description text NOT NULL,
  reference text,
  CONSTRAINT check_payables_kind_value CHECK (kind IN ('bill', 'purchase')),
  CONSTRAINT check_payables_item_kind_value CHECK (item_kind IN ('stock', 'non_stock')),
  CONSTRAINT check_payables_bill_non_stock CHECK (kind = 'purchase' OR item_kind = 'non_stock'),
  CONSTRAINT check_payables_stock_without_category CHECK (item_kind = 'non_stock' OR category_id IS NULL),
  CONSTRAINT check_payables_amount_positive CHECK (amount > 0),
  CONSTRAINT check_payables_due_date_order CHECK (due_date IS NULL OR due_date >= document_date),
  CONSTRAINT check_payables_revision_positive CHECK (revision >= 1),
  CONSTRAINT check_payables_version_positive CHECK (version >= 1),
  CONSTRAINT check_payables_description_length CHECK (char_length(description) BETWEEN 1 AND 200),
  CONSTRAINT check_payables_reference_length CHECK (reference IS NULL OR char_length(reference) BETWEEN 1 AND 60),
  CONSTRAINT unique_payables_business_id_id UNIQUE (business_id, id)
);
-- Daftar hutang diurutkan dari jatuh tempo terdekat; yang tanpa jatuh tempo di belakang.
CREATE INDEX IF NOT EXISTS index_payables_on_business_id_and_due_order ON payables (business_id, (COALESCE(due_date, DATE '9999-12-31')), id);
CREATE INDEX IF NOT EXISTS index_payables_on_business_id_and_outlet_id ON payables (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_payables_on_business_id_and_supplier_id ON payables (business_id, supplier_id);
CREATE INDEX IF NOT EXISTS index_payables_on_business_id_and_category_id ON payables (business_id, category_id);
CREATE INDEX IF NOT EXISTS index_payables_on_created_by_account_id ON payables (created_by_account_id);

-- Pembayaran sekali atau cicilan; yang bersumber pengeluaran kasir dijurnal oleh posting harian, bukan dari sini.
CREATE TABLE IF NOT EXISTS payable_payments (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  payable_id uuid NOT NULL,
  fund_account_id uuid,
  pos_expense_id uuid,
  created_by_account_id uuid NOT NULL,
  -- Kosong pada pembayaran batal berarti dibatalkan sistem (pengeluaran kasirnya dihapus atau berubah).
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  paid_on date NOT NULL,
  amount numeric(14,2) NOT NULL,
  source text NOT NULL,
  note text,
  CONSTRAINT check_payable_payments_source_value CHECK (source IN ('manual', 'pos_expense')),
  CONSTRAINT check_payable_payments_source_pair CHECK (
    (source = 'manual' AND fund_account_id IS NOT NULL AND pos_expense_id IS NULL) OR (source = 'pos_expense' AND pos_expense_id IS NOT NULL AND fund_account_id IS NULL)
  ),
  CONSTRAINT check_payable_payments_amount_positive CHECK (amount > 0),
  CONSTRAINT check_payable_payments_note_length CHECK (note IS NULL OR char_length(note) BETWEEN 1 AND 200),
  CONSTRAINT unique_payable_payments_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_payable_payments_on_business_id_and_payable_id ON payable_payments (business_id, payable_id, paid_on, id);
CREATE INDEX IF NOT EXISTS index_payable_payments_on_business_id_and_fund_account_id ON payable_payments (business_id, fund_account_id);
-- Satu pengeluaran kasir hanya melunasi satu hutang selama pembayarannya aktif.
CREATE UNIQUE INDEX IF NOT EXISTS unique_payable_payments_business_id_pos_expense_id_active ON payable_payments (business_id, pos_expense_id) WHERE voided_at IS NULL AND pos_expense_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS index_payable_payments_on_business_id_and_pos_expense_id ON payable_payments (business_id, pos_expense_id);
CREATE INDEX IF NOT EXISTS index_payable_payments_on_created_by_account_id ON payable_payments (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_payable_payments_on_voided_by_account_id ON payable_payments (voided_by_account_id);

-- Karyawan yang digaji; tertaut ke pengguna kasir bila ada, atau dibuat langsung untuk karyawan tanpa akun kasir.
CREATE TABLE IF NOT EXISTS employees (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  pos_user_id uuid,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  joined_on date,
  left_on date,
  version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  name_folded text NOT NULL,
  CONSTRAINT check_employees_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_employees_name_folded_length CHECK (char_length(name_folded) BETWEEN 1 AND 480),
  CONSTRAINT check_employees_left_on_order CHECK (left_on IS NULL OR joined_on IS NULL OR left_on >= joined_on),
  CONSTRAINT check_employees_version_positive CHECK (version >= 1),
  CONSTRAINT unique_employees_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_employees_business_id_pos_user_id ON employees (business_id, pos_user_id);
CREATE INDEX IF NOT EXISTS index_employees_on_business_id_and_name_folded ON employees (business_id, name_folded, id);
CREATE INDEX IF NOT EXISTS index_employees_on_business_id_and_outlet_id ON employees (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_employees_on_created_by_account_id ON employees (created_by_account_id);

-- Tarif gaji berlaku mulai tanggal tertentu; perubahan menambah baris baru supaya slip lama tetap bisa dijelaskan.
CREATE TABLE IF NOT EXISTS employee_pay_terms (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  employee_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  effective_from date NOT NULL,
  base_amount numeric(14,2) NOT NULL,
  -- Upah lembur per jam; kosong berarti lembur tidak dibayar lewat slip.
  overtime_hourly_amount numeric(14,2),
  -- Potongan per hari tidak masuk tanpa keterangan; kosong berarti tidak dipotong.
  absence_daily_amount numeric(14,2),
  pay_basis text NOT NULL,
  CONSTRAINT check_employee_pay_terms_pay_basis_value CHECK (pay_basis IN ('monthly', 'daily', 'hourly')),
  CONSTRAINT check_employee_pay_terms_base_amount_positive CHECK (base_amount > 0),
  CONSTRAINT check_employee_pay_terms_overtime_hourly_amount_positive CHECK (overtime_hourly_amount IS NULL OR overtime_hourly_amount > 0),
  CONSTRAINT check_employee_pay_terms_absence_daily_amount_positive CHECK (absence_daily_amount IS NULL OR absence_daily_amount > 0),
  CONSTRAINT unique_employee_pay_terms_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_employee_pay_terms_employee_id_effective_from ON employee_pay_terms (business_id, employee_id, effective_from);
CREATE INDEX IF NOT EXISTS index_employee_pay_terms_on_created_by_account_id ON employee_pay_terms (created_by_account_id);

-- Tunjangan atau potongan buatan pengelola usaha.
CREATE TABLE IF NOT EXISTS payroll_components (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  version integer NOT NULL DEFAULT 1,
  kind text NOT NULL,
  amount_type text NOT NULL,
  deduction_account text,
  name text NOT NULL,
  name_folded text NOT NULL,
  CONSTRAINT check_payroll_components_kind_value CHECK (kind IN ('allowance', 'deduction')),
  -- Akun kredit potongan: pelunasan kasbon, denda, atau uang yang dipotong untuk disetor (iuran jaminan sosial, pajak karyawan); hanya untuk potongan.
  CONSTRAINT check_payroll_components_deduction_account_value CHECK (
    deduction_account IN ('employee_receivables', 'other_income', 'social_security_payable', 'employee_income_tax_payable')
  ),
  CONSTRAINT check_payroll_components_deduction_account_kind CHECK ((kind = 'deduction') = (deduction_account IS NOT NULL)),
  CONSTRAINT check_payroll_components_amount_type_value CHECK (amount_type IN ('fixed_amount', 'per_attendance_day', 'percent_of_base')),
  CONSTRAINT check_payroll_components_name_length CHECK (char_length(name) BETWEEN 1 AND 60),
  CONSTRAINT check_payroll_components_name_folded_length CHECK (char_length(name_folded) BETWEEN 1 AND 240),
  CONSTRAINT check_payroll_components_version_positive CHECK (version >= 1),
  CONSTRAINT unique_payroll_components_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_payroll_components_business_id_name_folded_active ON payroll_components (business_id, name_folded) WHERE archived_at IS NULL;
CREATE INDEX IF NOT EXISTS index_payroll_components_on_business_id_and_name_folded ON payroll_components (business_id, name_folded, id);
CREATE INDEX IF NOT EXISTS index_payroll_components_on_created_by_account_id ON payroll_components (created_by_account_id);

-- Komponen yang dipasang ke satu karyawan dengan nilainya sendiri dan masa berlaku.
CREATE TABLE IF NOT EXISTS employee_components (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  employee_id uuid NOT NULL,
  component_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  effective_from date NOT NULL,
  effective_until date,
  amount numeric(14,2),
  rate_percent numeric(7,4),
  version integer NOT NULL DEFAULT 1,
  CONSTRAINT check_employee_components_value_one CHECK (num_nonnulls(amount, rate_percent) = 1),
  CONSTRAINT check_employee_components_amount_positive CHECK (amount IS NULL OR amount > 0),
  CONSTRAINT check_employee_components_rate_percent_range CHECK (rate_percent IS NULL OR (rate_percent > 0 AND rate_percent <= 100)),
  CONSTRAINT check_employee_components_effective_order CHECK (effective_until IS NULL OR effective_until >= effective_from),
  CONSTRAINT check_employee_components_version_positive CHECK (version >= 1),
  CONSTRAINT unique_employee_components_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_employee_components_on_business_id_and_employee_id ON employee_components (business_id, employee_id, effective_from, id);
CREATE INDEX IF NOT EXISTS index_employee_components_on_business_id_and_component_id ON employee_components (business_id, component_id);
CREATE INDEX IF NOT EXISTS index_employee_components_on_created_by_account_id ON employee_components (created_by_account_id);

-- Penyusunan gaji satu cabang untuk satu periode: draf dihitung ulang sesuka owner, disetujui menulis jurnal, dibatalkan membalik jurnal.
CREATE TABLE IF NOT EXISTS payroll_runs (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  approved_by_account_id uuid,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  calculated_at timestamptz NOT NULL DEFAULT now(),
  approved_at timestamptz,
  voided_at timestamptz,
  period_start date NOT NULL,
  period_end date NOT NULL,
  total_net numeric(14,2) NOT NULL DEFAULT 0,
  paid_amount numeric(14,2) NOT NULL DEFAULT 0,
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft',
  CONSTRAINT check_payroll_runs_status_value CHECK (status IN ('draft', 'approved', 'voided')),
  CONSTRAINT check_payroll_runs_period_order CHECK (period_end >= period_start AND period_end < period_start + 62),
  CONSTRAINT check_payroll_runs_approved_pair CHECK ((approved_at IS NULL) = (approved_by_account_id IS NULL)),
  CONSTRAINT check_payroll_runs_voided_pair CHECK ((status = 'voided') = (voided_at IS NOT NULL) AND (voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_payroll_runs_paid_range CHECK (paid_amount >= 0 AND paid_amount <= GREATEST(total_net, 0)),
  CONSTRAINT check_payroll_runs_version_positive CHECK (version >= 1),
  CONSTRAINT unique_payroll_runs_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_payroll_runs_on_business_id_and_outlet_id ON payroll_runs (business_id, outlet_id, period_start DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_payroll_runs_on_business_id_and_period_start ON payroll_runs (business_id, period_start DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_payroll_runs_on_created_by_account_id ON payroll_runs (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_payroll_runs_on_approved_by_account_id ON payroll_runs (approved_by_account_id);
CREATE INDEX IF NOT EXISTS index_payroll_runs_on_voided_by_account_id ON payroll_runs (voided_by_account_id);

-- Slip satu karyawan dalam satu penyusunan; masukan (hari hadir, jam lembur, tarif) disimpan supaya slip tetap terjelaskan.
CREATE TABLE IF NOT EXISTS payroll_run_lines (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  run_id uuid NOT NULL,
  employee_id uuid NOT NULL,
  earnings numeric(14,2) NOT NULL,
  deductions numeric(14,2) NOT NULL,
  net_pay numeric(14,2) NOT NULL,
  missing text[] NOT NULL DEFAULT '{}',
  inputs jsonb NOT NULL,
  employee_name text NOT NULL,
  CONSTRAINT check_payroll_run_lines_net_pay_sum CHECK (net_pay = earnings - deductions),
  CONSTRAINT check_payroll_run_lines_inputs_size CHECK (pg_column_size(inputs) <= 16384),
  CONSTRAINT check_payroll_run_lines_missing_size CHECK (cardinality(missing) <= 8),
  CONSTRAINT check_payroll_run_lines_employee_name_length CHECK (char_length(employee_name) BETWEEN 1 AND 120),
  CONSTRAINT unique_payroll_run_lines_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_payroll_run_lines_run_id_employee_id ON payroll_run_lines (business_id, run_id, employee_id);
CREATE INDEX IF NOT EXISTS index_payroll_run_lines_on_business_id_and_employee_id ON payroll_run_lines (business_id, employee_id);

-- Baris rincian slip: penghasilan dan potongan.
CREATE TABLE IF NOT EXISTS payroll_run_items (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  line_id uuid NOT NULL,
  component_id uuid,
  amount numeric(14,2) NOT NULL,
  quantity numeric(10,2),
  position smallint NOT NULL,
  kind text NOT NULL,
  code text NOT NULL,
  label text NOT NULL,
  deduction_account text,
  CONSTRAINT check_payroll_run_items_kind_value CHECK (kind IN ('earning', 'deduction')),
  CONSTRAINT check_payroll_run_items_deduction_account_value CHECK (
    deduction_account IS NULL OR deduction_account IN ('employee_receivables', 'other_income', 'social_security_payable', 'employee_income_tax_payable')
  ),
  CONSTRAINT check_payroll_run_items_code_length CHECK (char_length(code) BETWEEN 1 AND 80),
  CONSTRAINT check_payroll_run_items_label_length CHECK (char_length(label) BETWEEN 1 AND 120),
  CONSTRAINT unique_payroll_run_items_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_payroll_run_items_line_id_position ON payroll_run_items (business_id, line_id, position);
CREATE INDEX IF NOT EXISTS index_payroll_run_items_on_business_id_and_component_id ON payroll_run_items (business_id, component_id);

-- Pembayaran gaji bersih dari akun kas.
CREATE TABLE IF NOT EXISTS payroll_payments (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  run_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  paid_on date NOT NULL,
  amount numeric(14,2) NOT NULL,
  CONSTRAINT check_payroll_payments_amount_positive CHECK (amount > 0),
  CONSTRAINT check_payroll_payments_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT unique_payroll_payments_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_payroll_payments_on_business_id_and_run_id ON payroll_payments (business_id, run_id, paid_on, id);
CREATE INDEX IF NOT EXISTS index_payroll_payments_on_business_id_and_cash_account_id ON payroll_payments (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_payroll_payments_on_created_by_account_id ON payroll_payments (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_payroll_payments_on_voided_by_account_id ON payroll_payments (voided_by_account_id);

-- Uang masuk selain penjualan (sewa, bunga, penjualan barang bekas): debit akun kas, kredit akun pendapatan yang dipilih.
CREATE TABLE IF NOT EXISTS other_receipts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  income_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  received_on date NOT NULL,
  amount numeric(14,2) NOT NULL,
  description text NOT NULL,
  description_folded text NOT NULL,
  CONSTRAINT check_other_receipts_amount_positive CHECK (amount > 0),
  CONSTRAINT check_other_receipts_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_other_receipts_description_length CHECK (char_length(description) BETWEEN 1 AND 200),
  CONSTRAINT check_other_receipts_description_folded_length CHECK (char_length(description_folded) BETWEEN 1 AND 800),
  CONSTRAINT unique_other_receipts_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_business_id_and_received_on ON other_receipts (business_id, received_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_business_id_and_outlet_id ON other_receipts (business_id, outlet_id, received_on DESC, id DESC);
-- Usulan akun pendapatan dari keterangan yang sama sebelumnya.
CREATE INDEX IF NOT EXISTS index_other_receipts_on_business_id_and_description_folded ON other_receipts (business_id, description_folded, received_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_business_id_and_cash_account_id ON other_receipts (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_business_id_and_income_account_id ON other_receipts (business_id, income_account_id);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_created_by_account_id ON other_receipts (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_other_receipts_on_voided_by_account_id ON other_receipts (voided_by_account_id);

-- Setoran modal pemilik (debit kas, kredit Modal Pemilik) dan prive (debit Prive, kredit kas).
CREATE TABLE IF NOT EXISTS capital_movements (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  moved_on date NOT NULL,
  amount numeric(14,2) NOT NULL,
  kind text NOT NULL,
  description text NOT NULL,
  CONSTRAINT check_capital_movements_kind_value CHECK (kind IN ('deposit', 'drawing')),
  CONSTRAINT check_capital_movements_amount_positive CHECK (amount > 0),
  CONSTRAINT check_capital_movements_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_capital_movements_description_length CHECK (char_length(description) BETWEEN 1 AND 200),
  CONSTRAINT unique_capital_movements_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_capital_movements_on_business_id_and_moved_on ON capital_movements (business_id, moved_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_capital_movements_on_business_id_and_outlet_id ON capital_movements (business_id, outlet_id, moved_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_capital_movements_on_business_id_and_cash_account_id ON capital_movements (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_capital_movements_on_created_by_account_id ON capital_movements (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_capital_movements_on_voided_by_account_id ON capital_movements (voided_by_account_id);

-- Saldo awal yang tidak ada di kasir (kas sebelum memakai kasir, bank, aset, hutang, pinjaman lama); satu set per usaha, lawannya Modal Pemilik.
CREATE TABLE IF NOT EXISTS opening_balance_sets (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  updated_by_account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  opening_on date NOT NULL,
  version integer NOT NULL DEFAULT 1,
  CONSTRAINT check_opening_balance_sets_version_positive CHECK (version >= 1),
  CONSTRAINT unique_opening_balance_sets_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_opening_balance_sets_business_id ON opening_balance_sets (business_id);
CREATE INDEX IF NOT EXISTS index_opening_balance_sets_on_updated_by_account_id ON opening_balance_sets (updated_by_account_id);

CREATE TABLE IF NOT EXISTS opening_balance_lines (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  set_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  account_id uuid NOT NULL,
  amount numeric(14,2) NOT NULL,
  CONSTRAINT check_opening_balance_lines_amount_positive CHECK (amount > 0),
  CONSTRAINT unique_opening_balance_lines_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_opening_balance_lines_set_outlet_account ON opening_balance_lines (business_id, set_id, outlet_id, account_id);
CREATE INDEX IF NOT EXISTS index_opening_balance_lines_on_business_id_and_outlet_id ON opening_balance_lines (business_id, outlet_id);
CREATE INDEX IF NOT EXISTS index_opening_balance_lines_on_business_id_and_account_id ON opening_balance_lines (business_id, account_id);

-- Pinjaman yang diterima usaha; pinjaman lama yang sudah ada di saldo awal dicatat tanpa jurnal penerimaan supaya cicilannya bisa dilacak.
CREATE TABLE IF NOT EXISTS loans (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  received_on date NOT NULL,
  due_on date,
  principal numeric(14,2) NOT NULL,
  paid_principal numeric(14,2) NOT NULL DEFAULT 0,
  version integer NOT NULL DEFAULT 1,
  in_opening_balance boolean NOT NULL DEFAULT false,
  lender text NOT NULL,
  description text NOT NULL DEFAULT '',
  CONSTRAINT check_loans_principal_positive CHECK (principal > 0),
  CONSTRAINT check_loans_paid_principal_range CHECK (paid_principal >= 0 AND paid_principal <= principal),
  CONSTRAINT check_loans_cash_account_pair CHECK (in_opening_balance = (cash_account_id IS NULL)),
  CONSTRAINT check_loans_due_order CHECK (due_on IS NULL OR due_on >= received_on),
  CONSTRAINT check_loans_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_loans_lender_length CHECK (char_length(lender) BETWEEN 1 AND 120),
  CONSTRAINT check_loans_description_length CHECK (char_length(description) <= 200),
  CONSTRAINT check_loans_version_positive CHECK (version >= 1),
  CONSTRAINT unique_loans_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_loans_on_business_id_and_received_on ON loans (business_id, received_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_loans_on_business_id_and_outlet_id ON loans (business_id, outlet_id, received_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_loans_on_business_id_and_cash_account_id ON loans (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_loans_on_created_by_account_id ON loans (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_loans_on_voided_by_account_id ON loans (voided_by_account_id);

-- Cicilan pinjaman: pokok mengurangi pinjaman, bunga menjadi beban.
CREATE TABLE IF NOT EXISTS loan_payments (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  loan_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  paid_on date NOT NULL,
  principal numeric(14,2) NOT NULL,
  interest numeric(14,2) NOT NULL DEFAULT 0,
  CONSTRAINT check_loan_payments_amounts CHECK (principal >= 0 AND interest >= 0 AND principal + interest > 0),
  CONSTRAINT check_loan_payments_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT unique_loan_payments_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_loan_payments_on_business_id_and_loan_id ON loan_payments (business_id, loan_id, paid_on, id);
CREATE INDEX IF NOT EXISTS index_loan_payments_on_business_id_and_cash_account_id ON loan_payments (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_loan_payments_on_created_by_account_id ON loan_payments (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_loan_payments_on_voided_by_account_id ON loan_payments (voided_by_account_id);

-- Aset tetap dengan penyusutan garis lurus per bulan; aset lama dari Saldo Awal dicatat tanpa jurnal perolehan.
CREATE TABLE IF NOT EXISTS fixed_assets (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid,
  disposal_cash_account_id uuid,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  disposed_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  in_service_on date NOT NULL,
  -- Bulan pertama yang disusutkan sistem; aset lama mulai setelah tanggal saldo awal.
  depreciation_from date NOT NULL,
  -- Bulan terakhir yang sudah dibukukan; kosong berarti belum ada.
  depreciated_through date,
  disposed_on date,
  cost numeric(14,2) NOT NULL,
  salvage_value numeric(14,2) NOT NULL DEFAULT 0,
  -- Penyusutan sebelum depreciation_from (aset lama), sudah termasuk di Saldo Awal.
  accumulated_before numeric(14,2) NOT NULL DEFAULT 0,
  disposal_proceeds numeric(14,2),
  version integer NOT NULL DEFAULT 1,
  useful_life_months smallint NOT NULL,
  acquisition text NOT NULL,
  category text NOT NULL,
  name text NOT NULL,
  CONSTRAINT check_fixed_assets_acquisition_value CHECK (acquisition IN ('purchase', 'opening')),
  CONSTRAINT check_fixed_assets_acquisition_cash CHECK ((acquisition = 'purchase') = (cash_account_id IS NOT NULL)),
  CONSTRAINT check_fixed_assets_category_value CHECK (category IN ('equipment', 'furniture', 'renovation', 'building', 'vehicle', 'other')),
  CONSTRAINT check_fixed_assets_amounts CHECK (
    cost > 0 AND salvage_value >= 0 AND accumulated_before >= 0 AND salvage_value + accumulated_before <= cost
  ),
  CONSTRAINT check_fixed_assets_useful_life_range CHECK (useful_life_months BETWEEN 1 AND 600),
  CONSTRAINT check_fixed_assets_depreciation_from_month CHECK (date_trunc('month', depreciation_from) = depreciation_from AND depreciation_from >= date_trunc('month', in_service_on)),
  CONSTRAINT check_fixed_assets_depreciated_through_month CHECK (depreciated_through IS NULL OR date_trunc('month', depreciated_through) = depreciated_through),
  CONSTRAINT check_fixed_assets_disposal_pair CHECK (
    (disposed_on IS NULL) = (disposed_by_account_id IS NULL) AND (disposed_on IS NULL) = (disposal_proceeds IS NULL)
    AND (disposal_cash_account_id IS NULL OR disposed_on IS NOT NULL) AND (disposed_on IS NULL OR disposed_on >= in_service_on)
  ),
  CONSTRAINT check_fixed_assets_disposal_proceeds_non_negative CHECK (disposal_proceeds IS NULL OR disposal_proceeds >= 0),
  CONSTRAINT check_fixed_assets_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_fixed_assets_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_fixed_assets_version_positive CHECK (version >= 1),
  CONSTRAINT unique_fixed_assets_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_business_id_and_in_service_on ON fixed_assets (business_id, in_service_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_business_id_and_outlet_id ON fixed_assets (business_id, outlet_id, in_service_on DESC, id DESC);
-- Untuk pembukuan penyusutan bulanan: aset aktif yang belum disusutkan sampai bulan lalu.
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_business_id_and_depreciated_through ON fixed_assets (business_id, depreciated_through, id)
  WHERE voided_at IS NULL;
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_business_id_and_cash_account_id ON fixed_assets (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_business_id_and_disposal_cash_account_id ON fixed_assets (business_id, disposal_cash_account_id);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_created_by_account_id ON fixed_assets (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_voided_by_account_id ON fixed_assets (voided_by_account_id);
CREATE INDEX IF NOT EXISTS index_fixed_assets_on_disposed_by_account_id ON fixed_assets (disposed_by_account_id);

-- Setoran pajak penjualan ke daerah untuk satu masa pajak (bulan): mengurangi Hutang Pajak Penjualan.
CREATE TABLE IF NOT EXISTS tax_payments (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  cash_account_id uuid NOT NULL,
  created_by_account_id uuid NOT NULL,
  voided_by_account_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  paid_on date NOT NULL,
  -- Awal bulan masa pajak yang disetor.
  tax_period date NOT NULL,
  amount numeric(14,2) NOT NULL,
  reference text NOT NULL DEFAULT '',
  CONSTRAINT check_tax_payments_amount_positive CHECK (amount > 0),
  CONSTRAINT check_tax_payments_tax_period_month CHECK (date_trunc('month', tax_period) = tax_period),
  CONSTRAINT check_tax_payments_voided_pair CHECK ((voided_at IS NULL) = (voided_by_account_id IS NULL)),
  CONSTRAINT check_tax_payments_reference_length CHECK (char_length(reference) <= 120),
  CONSTRAINT unique_tax_payments_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_tax_payments_on_business_id_and_paid_on ON tax_payments (business_id, paid_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_tax_payments_on_business_id_and_outlet_id ON tax_payments (business_id, outlet_id, paid_on DESC, id DESC);
CREATE INDEX IF NOT EXISTS index_tax_payments_on_business_id_and_cash_account_id ON tax_payments (business_id, cash_account_id);
CREATE INDEX IF NOT EXISTS index_tax_payments_on_created_by_account_id ON tax_payments (created_by_account_id);
CREATE INDEX IF NOT EXISTS index_tax_payments_on_voided_by_account_id ON tax_payments (voided_by_account_id);
"""

FOREIGN_KEYS = (
    ("idempotency_keys", "fk_idempotency_keys_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("idempotency_keys", "fk_idempotency_keys_account_id_accounts", "FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("suppliers", "fk_suppliers_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("suppliers", "fk_suppliers_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("suppliers", "fk_suppliers_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("expense_categories", "fk_expense_categories_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    (
        "expense_categories",
        "fk_expense_categories_ledger_account_id_ledger_accounts",
        "FOREIGN KEY (business_id, ledger_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT",
    ),
    ("expense_categories", "fk_expense_categories_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("expense_category_rules", "fk_expense_category_rules_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    (
        "expense_category_rules",
        "fk_expense_category_rules_category_id_expense_categories",
        "FOREIGN KEY (business_id, category_id) REFERENCES expense_categories (business_id, id) ON DELETE RESTRICT",
    ),
    ("expense_category_rules", "fk_expense_category_rules_updated_by_account_id_accounts", "FOREIGN KEY (updated_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("expense_classifications", "fk_expense_classifications_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    (
        "expense_classifications",
        "fk_expense_classifications_pos_expense_id_pos_expenses",
        "FOREIGN KEY (business_id, pos_expense_id) REFERENCES pos_expenses (business_id, id) ON DELETE RESTRICT",
    ),
    (
        "expense_classifications",
        "fk_expense_classifications_category_id_expense_categories",
        "FOREIGN KEY (business_id, category_id) REFERENCES expense_categories (business_id, id) ON DELETE RESTRICT",
    ),
    (
        "expense_classifications",
        "fk_expense_classifications_supplier_id_suppliers",
        "FOREIGN KEY (business_id, supplier_id) REFERENCES suppliers (business_id, id) ON DELETE RESTRICT",
    ),
    (
        "expense_classifications",
        "fk_expense_classifications_payable_id_payables",
        "FOREIGN KEY (business_id, payable_id) REFERENCES payables (business_id, id) ON DELETE RESTRICT",
    ),
    ("payables", "fk_payables_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payables", "fk_payables_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("payables", "fk_payables_supplier_id_suppliers", "FOREIGN KEY (business_id, supplier_id) REFERENCES suppliers (business_id, id) ON DELETE RESTRICT"),
    ("payables", "fk_payables_category_id_expense_categories", "FOREIGN KEY (business_id, category_id) REFERENCES expense_categories (business_id, id) ON DELETE RESTRICT"),
    ("payables", "fk_payables_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payable_payments", "fk_payable_payments_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payable_payments", "fk_payable_payments_payable_id_payables", "FOREIGN KEY (business_id, payable_id) REFERENCES payables (business_id, id) ON DELETE RESTRICT"),
    (
        "payable_payments",
        "fk_payable_payments_fund_account_id_ledger_accounts",
        "FOREIGN KEY (business_id, fund_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT",
    ),
    ("payable_payments", "fk_payable_payments_pos_expense_id_pos_expenses", "FOREIGN KEY (business_id, pos_expense_id) REFERENCES pos_expenses (business_id, id) ON DELETE RESTRICT"),
    ("payable_payments", "fk_payable_payments_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payable_payments", "fk_payable_payments_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("employees", "fk_employees_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("employees", "fk_employees_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("employees", "fk_employees_pos_user_id_pos_users", "FOREIGN KEY (business_id, pos_user_id) REFERENCES pos_users (business_id, id) ON DELETE RESTRICT"),
    ("employees", "fk_employees_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("employee_pay_terms", "fk_employee_pay_terms_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("employee_pay_terms", "fk_employee_pay_terms_employee_id_employees", "FOREIGN KEY (business_id, employee_id) REFERENCES employees (business_id, id) ON DELETE RESTRICT"),
    ("employee_pay_terms", "fk_employee_pay_terms_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_components", "fk_payroll_components_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payroll_components", "fk_payroll_components_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("employee_components", "fk_employee_components_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("employee_components", "fk_employee_components_employee_id_employees", "FOREIGN KEY (business_id, employee_id) REFERENCES employees (business_id, id) ON DELETE RESTRICT"),
    (
        "employee_components",
        "fk_employee_components_component_id_payroll_components",
        "FOREIGN KEY (business_id, component_id) REFERENCES payroll_components (business_id, id) ON DELETE RESTRICT",
    ),
    ("employee_components", "fk_employee_components_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_runs", "fk_payroll_runs_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payroll_runs", "fk_payroll_runs_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("payroll_runs", "fk_payroll_runs_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_runs", "fk_payroll_runs_approved_by_account_id_accounts", "FOREIGN KEY (approved_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_runs", "fk_payroll_runs_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_run_lines", "fk_payroll_run_lines_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payroll_run_lines", "fk_payroll_run_lines_run_id_payroll_runs", "FOREIGN KEY (business_id, run_id) REFERENCES payroll_runs (business_id, id) ON DELETE CASCADE"),
    ("payroll_run_lines", "fk_payroll_run_lines_employee_id_employees", "FOREIGN KEY (business_id, employee_id) REFERENCES employees (business_id, id) ON DELETE RESTRICT"),
    ("payroll_run_items", "fk_payroll_run_items_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payroll_run_items", "fk_payroll_run_items_line_id_payroll_run_lines", "FOREIGN KEY (business_id, line_id) REFERENCES payroll_run_lines (business_id, id) ON DELETE CASCADE"),
    ("payroll_run_items", "fk_payroll_run_items_component_id_payroll_components", "FOREIGN KEY (business_id, component_id) REFERENCES payroll_components (business_id, id) ON DELETE RESTRICT"),
    ("payroll_payments", "fk_payroll_payments_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("payroll_payments", "fk_payroll_payments_run_id_payroll_runs", "FOREIGN KEY (business_id, run_id) REFERENCES payroll_runs (business_id, id) ON DELETE RESTRICT"),
    ("payroll_payments", "fk_payroll_payments_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("payroll_payments", "fk_payroll_payments_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("payroll_payments", "fk_payroll_payments_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_income_account_id_ledger_accounts", "FOREIGN KEY (business_id, income_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("other_receipts", "fk_other_receipts_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("capital_movements", "fk_capital_movements_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("capital_movements", "fk_capital_movements_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("capital_movements", "fk_capital_movements_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("capital_movements", "fk_capital_movements_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("capital_movements", "fk_capital_movements_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("opening_balance_sets", "fk_opening_balance_sets_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("opening_balance_sets", "fk_opening_balance_sets_updated_by_account_id_accounts", "FOREIGN KEY (updated_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("opening_balance_lines", "fk_opening_balance_lines_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("opening_balance_lines", "fk_opening_balance_lines_set_id_opening_balance_sets", "FOREIGN KEY (business_id, set_id) REFERENCES opening_balance_sets (business_id, id) ON DELETE CASCADE"),
    ("opening_balance_lines", "fk_opening_balance_lines_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("opening_balance_lines", "fk_opening_balance_lines_account_id_ledger_accounts", "FOREIGN KEY (business_id, account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("loans", "fk_loans_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("loans", "fk_loans_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("loans", "fk_loans_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("loans", "fk_loans_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("loans", "fk_loans_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("loan_payments", "fk_loan_payments_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("loan_payments", "fk_loan_payments_loan_id_loans", "FOREIGN KEY (business_id, loan_id) REFERENCES loans (business_id, id) ON DELETE RESTRICT"),
    ("loan_payments", "fk_loan_payments_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("loan_payments", "fk_loan_payments_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("loan_payments", "fk_loan_payments_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_disposal_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, disposal_cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("fixed_assets", "fk_fixed_assets_disposed_by_account_id_accounts", "FOREIGN KEY (disposed_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("tax_payments", "fk_tax_payments_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("tax_payments", "fk_tax_payments_outlet_id_business_outlets", "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"),
    ("tax_payments", "fk_tax_payments_cash_account_id_ledger_accounts", "FOREIGN KEY (business_id, cash_account_id) REFERENCES ledger_accounts (business_id, id) ON DELETE RESTRICT"),
    ("tax_payments", "fk_tax_payments_created_by_account_id_accounts", "FOREIGN KEY (created_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("tax_payments", "fk_tax_payments_voided_by_account_id_accounts", "FOREIGN KEY (voided_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("expense_classifications", "fk_expense_classifications_classified_by_account_id_accounts", "FOREIGN KEY (classified_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
)

TABLES = (
    "idempotency_keys",
    "suppliers",
    "expense_categories",
    "expense_category_rules",
    "expense_classifications",
    "payables",
    "payable_payments",
    "employees",
    "employee_pay_terms",
    "payroll_components",
    "employee_components",
    "payroll_runs",
    "payroll_run_lines",
    "payroll_run_items",
    "payroll_payments",
    "other_receipts",
    "capital_movements",
    "opening_balance_sets",
    "opening_balance_lines",
    "loans",
    "loan_payments",
    "fixed_assets",
    "tax_payments",
)
# DELETE pada data master hanya untuk salah ketik; baris yang sudah dirujuk tetap dilindungi foreign key ON DELETE RESTRICT.
GRANTS = {
    "idempotency_keys": "SELECT, INSERT, UPDATE, DELETE",
    # Toko yang salah ditautkan dan belum pernah disinkronkan boleh dihapus; yang sudah berdata ditolak foreign key.
    "store_links": "DELETE",
    "business_outlets": "DELETE",
    "suppliers": "SELECT, INSERT, UPDATE, DELETE",
    "expense_categories": "SELECT, INSERT, UPDATE, DELETE",
    "expense_category_rules": "SELECT, INSERT, UPDATE, DELETE",
    "expense_classifications": "SELECT, INSERT, UPDATE, DELETE",
    "payables": "SELECT, INSERT, UPDATE",
    "payable_payments": "SELECT, INSERT, UPDATE",
    "employees": "SELECT, INSERT, UPDATE, DELETE",
    "employee_pay_terms": "SELECT, INSERT, DELETE",
    "payroll_components": "SELECT, INSERT, UPDATE, DELETE",
    "employee_components": "SELECT, INSERT, UPDATE, DELETE",
    "payroll_runs": "SELECT, INSERT, UPDATE",
    "payroll_run_lines": "SELECT, INSERT, DELETE",
    "payroll_run_items": "SELECT, INSERT, DELETE",
    "payroll_payments": "SELECT, INSERT, UPDATE",
    "other_receipts": "SELECT, INSERT, UPDATE",
    "capital_movements": "SELECT, INSERT, UPDATE",
    "opening_balance_sets": "SELECT, INSERT, UPDATE",
    "opening_balance_lines": "SELECT, INSERT, DELETE",
    "loans": "SELECT, INSERT, UPDATE",
    "loan_payments": "SELECT, INSERT, UPDATE",
    "fixed_assets": "SELECT, INSERT, UPDATE",
    "tax_payments": "SELECT, INSERT, UPDATE",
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
        "DROP TABLE IF EXISTS tax_payments, fixed_assets, loan_payments, loans, "
        "opening_balance_lines, opening_balance_sets, capital_movements, other_receipts, payroll_payments, payroll_run_items, payroll_run_lines, payroll_runs, "
        ""
        "employee_components, payroll_components, employee_pay_terms, employees, idempotency_keys, payable_payments, "
        "expense_classifications, payables, expense_category_rules, expense_categories, suppliers CASCADE;"
    )
