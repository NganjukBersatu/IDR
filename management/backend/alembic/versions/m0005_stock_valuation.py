"""Nilai stok bahan dengan rata-rata tertimbang bergerak (keputusan 13): cermin kartu bahan POS, nilai harian per bahan, dan antrean ulang.

stock_valuations menyimpan satu baris per (cabang, bahan, hari usaha) yang punya pergerakan: saldo akhir dan nilai setiap jenis
pergerakan. Perubahan kartu lama menandai bahan itu di stock_revaluations mulai hari tersebut, lalu proses latar menghitung ulang
dari hari itu ke depan.

Revision ID: m0005_stock_valuation
Revises: m0004_entry_choices
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0005_stock_valuation"
down_revision: str | None = "m0004_entry_choices"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
-- Hari usaha pertama yang ditarik dari kasir; saldo awal usaha dicatat sehari sebelumnya. Diisi penarik, hanya bisa mundur.
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS books_start_on date;
CREATE TABLE IF NOT EXISTS pos_ingredient_cards (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  created_at timestamptz NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  qty numeric(12,3) NOT NULL,
  unit_price numeric(14,2),
  -- Harga master bahan saat kartu pertama kali ditarik; tidak pernah ditimpa, supaya nilai lama tidak berubah saat harga master diganti.
  first_seen_master_price numeric(14,4),
  business_day date NOT NULL,
  pos_card_external_id text NOT NULL,
  ingredient_external_id text NOT NULL,
  ingredient_name text NOT NULL,
  kind text NOT NULL,
  expense_external_id text,
  order_external_id text,
  CONSTRAINT check_pos_ingredient_cards_external_length CHECK (char_length(pos_card_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_pos_ingredient_cards_ingredient_length CHECK (char_length(ingredient_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_pos_ingredient_cards_name_length CHECK (char_length(ingredient_name) BETWEEN 1 AND 255),
  CONSTRAINT check_pos_ingredient_cards_kind_value CHECK (kind IN ('masuk', 'keluar', 'rusak', 'rnd', 'penyesuaian')),
  CONSTRAINT check_pos_ingredient_cards_expense_length CHECK (expense_external_id IS NULL OR char_length(expense_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_pos_ingredient_cards_order_length CHECK (order_external_id IS NULL OR char_length(order_external_id) BETWEEN 1 AND 64),
  CONSTRAINT unique_pos_ingredient_cards_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pos_ingredient_cards_outlet_external ON pos_ingredient_cards (outlet_id, pos_card_external_id);
-- Urutan penilaian per bahan: hari usaha, waktu, lalu ID.
CREATE INDEX IF NOT EXISTS index_pos_ingredient_cards_on_outlet_ingredient_day ON pos_ingredient_cards (business_id, outlet_id, ingredient_external_id, business_day, created_at, id);
CREATE INDEX IF NOT EXISTS index_pos_ingredient_cards_on_business_id_business_day ON pos_ingredient_cards (business_id, business_day, id);

-- Nilai dalam rupiah; kuantitas dalam satuan bahan. Nilai keluar bertanda positif bila stok berkurang (pengembalian atau penambahan bernilai negatif).
CREATE TABLE IF NOT EXISTS stock_valuations (
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  closing_qty numeric(16,3) NOT NULL,
  closing_value numeric(16,2) NOT NULL,
  in_qty numeric(16,3) NOT NULL DEFAULT 0,
  in_value numeric(16,2) NOT NULL DEFAULT 0,
  unbilled_value numeric(16,2) NOT NULL DEFAULT 0,
  sale_value numeric(16,2) NOT NULL DEFAULT 0,
  usage_value numeric(16,2) NOT NULL DEFAULT 0,
  waste_value numeric(16,2) NOT NULL DEFAULT 0,
  rnd_value numeric(16,2) NOT NULL DEFAULT 0,
  adjustment_value numeric(16,2) NOT NULL DEFAULT 0,
  business_day date NOT NULL,
  ingredient_external_id text NOT NULL,
  ingredient_name text NOT NULL,
  CONSTRAINT pk_stock_valuations PRIMARY KEY (business_id, outlet_id, ingredient_external_id, business_day),
  CONSTRAINT check_stock_valuations_name_length CHECK (char_length(ingredient_name) BETWEEN 1 AND 255)
);
CREATE INDEX IF NOT EXISTS index_stock_valuations_on_business_id_outlet_id_day ON stock_valuations (business_id, outlet_id, business_day);

CREATE TABLE IF NOT EXISTS stock_revaluations (
  business_id uuid NOT NULL,
  outlet_id uuid NOT NULL,
  requested_at timestamptz NOT NULL DEFAULT now(),
  from_day date NOT NULL,
  ingredient_external_id text NOT NULL,
  CONSTRAINT pk_stock_revaluations PRIMARY KEY (business_id, outlet_id, ingredient_external_id)
);
"""

OUTLET = "FOREIGN KEY (business_id, outlet_id) REFERENCES business_outlets (business_id, id) ON DELETE RESTRICT"
FOREIGN_KEYS = (
    ("pos_ingredient_cards", "fk_pos_ingredient_cards_outlet_id_business_outlets", OUTLET),
    ("stock_valuations", "fk_stock_valuations_outlet_id_business_outlets", OUTLET),
    ("stock_revaluations", "fk_stock_revaluations_outlet_id_business_outlets", OUTLET),
)
TABLES = ("pos_ingredient_cards", "stock_valuations", "stock_revaluations")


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
    op.execute("ALTER TABLE businesses DROP COLUMN IF EXISTS books_start_on")
