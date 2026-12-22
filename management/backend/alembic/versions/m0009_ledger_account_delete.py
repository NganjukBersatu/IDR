"""Hak hapus akun buku besar untuk role aplikasi, supaya akun buatan pemilik yang belum pernah dipakai bisa dihapus; harga rata-rata terakhir di nilai stok harian.

Kolom closing_unit_cost dipakai menilai kartu keluar saat saldo nol atau minus. Semua bahan ditandai hitung ulang dari hari pertamanya,
karena nilai lama menilai kartu itu Rp 0. Down tidak membatalkan tanda hitung ulang: menghitung ulang selalu aman.

Revision ID: m0009_ledger_account_delete
Revises: m0008_store_brand
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0009_ledger_account_delete"
down_revision: str | None = "m0008_store_brand"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"


def upgrade() -> None:
    op.execute(TIMEOUTS)
    # Akun yang sudah punya jurnal atau dipakai fitur lain tetap dilindungi foreign key ON DELETE RESTRICT.
    op.execute("GRANT DELETE ON ledger_accounts TO mgmt_runtime")
    op.execute("ALTER TABLE stock_valuations ADD COLUMN IF NOT EXISTS closing_unit_cost numeric(22,6) NOT NULL DEFAULT 0")
    op.execute(
        "INSERT INTO stock_revaluations (business_id, outlet_id, ingredient_external_id, from_day) "
        "SELECT business_id, outlet_id, ingredient_external_id, min(business_day) FROM stock_valuations GROUP BY business_id, outlet_id, ingredient_external_id "
        "ON CONFLICT (business_id, outlet_id, ingredient_external_id) DO UPDATE SET from_day = least(stock_revaluations.from_day, excluded.from_day), requested_at = now()"
    )


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute("ALTER TABLE stock_valuations DROP COLUMN IF EXISTS closing_unit_cost")
    op.execute("REVOKE DELETE ON ledger_accounts FROM mgmt_runtime")
