"""Pintu publik untuk posting harian buku besar: akun beban efektif setiap pengeluaran operasional kasir pada satu cabang dan satu hari usaha."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.payables.service import LIABILITY_KEY

# Satu cabang tidak pernah mencatat sebanyak ini dalam sehari; melewatinya berarti data janggal yang harus diperiksa, bukan dipotong diam-diam.
DAY_LIMIT = 5000
# Pilihan per pengeluaran mengalahkan aturan nama barang; aturan ke kategori arsip sudah dilepas saat kategori diarsipkan.
EFFECTIVE = text(
    "SELECT e.id, e.amount, e.fund_source, COALESCE(chosen.ledger_account_id, ruled.ledger_account_id) AS account_id, c.payable_id, p.kind AS payable_kind "
    "FROM pos_expenses e "
    "LEFT JOIN expense_classifications c ON c.business_id = e.business_id AND c.pos_expense_id = e.id "
    "LEFT JOIN expense_categories chosen ON chosen.business_id = c.business_id AND chosen.id = c.category_id "
    "LEFT JOIN expense_category_rules r ON r.business_id = e.business_id AND r.item_name_folded = e.item_name_folded AND c.id IS NULL "
    "LEFT JOIN expense_categories ruled ON ruled.business_id = r.business_id AND ruled.id = r.category_id "
    "LEFT JOIN payables p ON p.business_id = c.business_id AND p.id = c.payable_id "
    "WHERE e.business_id = :business AND e.outlet_id = :outlet AND e.business_day = :day AND e.deleted_at IS NULL AND e.ingredient_external_id IS NULL "
    "ORDER BY e.id LIMIT :limit"
)


@dataclass(frozen=True)
class ExpenseAccount:
    pos_expense_id: str
    amount: Decimal
    fund_source: str
    # None berarti belum berkategori: dibukukan ke akun sistem other_operating_expense.
    account_id: str | None
    # Terisi bila pengeluaran ini melunasi tagihan: debitnya akun sistem liability_key, bukan account_id.
    settles_payable_id: str | None
    liability_key: str | None


class TooManyExpensesError(RuntimeError):
    """Hari dengan pengeluaran melebihi DAY_LIMIT; posting hari itu dihentikan supaya tidak ada jurnal yang terpotong."""


def effective_accounts(db: Session, business_id: str, outlet_id: str, business_day: date) -> list[ExpenseAccount]:
    """Pengeluaran operasional sah (bukan pembelian bahan, belum dihapus di kasir) beserta akun bebannya, urut menurut id."""
    rows = db.execute(EFFECTIVE, {"business": business_id, "outlet": outlet_id, "day": business_day, "limit": DAY_LIMIT + 1}).all()
    if len(rows) > DAY_LIMIT:
        raise TooManyExpensesError(f"lebih dari {DAY_LIMIT} pengeluaran pada {outlet_id} {business_day}")
    return [
        ExpenseAccount(
            str(row.id),
            row.amount,
            row.fund_source,
            None if row.account_id is None else str(row.account_id),
            None if row.payable_id is None else str(row.payable_id),
            None if row.payable_kind is None else LIABILITY_KEY[row.payable_kind],
        )
        for row in rows
    ]
