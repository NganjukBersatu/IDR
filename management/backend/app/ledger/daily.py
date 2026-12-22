"""Jurnal ringkasan harian per cabang dari data kasir (rancangan 8.3 dan 8.4), disusun ulang setiap kali hari itu berubah.

Sumber: angka harian POS (pos_daily_figures), nilai bahan rata-rata bergerak (stock_valuations), dan pengeluaran kasir
(pos_expenses lewat effective_accounts). Satu jurnal per
(cabang, hari usaha) dengan source_id tetap; perubahan menjadi revisi baru yang membalik revisi lama, sehingga jurnal lama tidak
pernah diubah. Angka bernilai negatif ditulis di sisi sebaliknya, karena satu baris jurnal hanya boleh bernilai positif.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.money import ZERO, money
from app.expense_categories.queries import effective_accounts
from app.ledger import stock_value
from app.ledger.posting import PostingLine, PostingRequest, post_latest

SOURCE_TYPE = "pos_daily"
# Ruang nama tetap untuk ID dokumen jurnal harian: (usaha, cabang, hari) yang sama selalu menghasilkan ID yang sama.
DAILY_NAMESPACE = uuid.UUID("6f1c2b0e-8a54-4f7e-9d3a-2c1b5e7f9a10")
CASH_METHOD_CODE = "tunai"
HUNDRED = Decimal(100)
FUND_ACCOUNTS = {"kas_laci": "cash_drawer", "uang_belanja": "petty_cash", "dana_lain": "owner_capital"}
REQUEST_BATCH = 50

FIGURES = text(
    "SELECT f.figure, f.ref_external_id, f.amount FROM pos_daily_figures f JOIN pos_daily_summaries s ON s.id = f.summary_id "
    "WHERE s.business_id = mgmt_business() AND s.outlet_id = :outlet AND s.business_day = :day ORDER BY f.figure, f.ref_external_id"
)
METHODS = text(
    "SELECT m.pos_payment_method_external_id, m.code, m.fee_percent, p.account_id FROM pos_payment_methods m LEFT JOIN payment_method_accounts p "
    "ON p.business_id = m.business_id AND p.payment_method_id = m.id WHERE m.business_id = mgmt_business() AND m.outlet_id = :outlet"
)
PURCHASES = text(
    "SELECT fund_source, sum(amount) AS amount FROM pos_expenses WHERE business_id = mgmt_business() AND outlet_id = :outlet AND business_day = :day "
    "AND deleted_at IS NULL AND ingredient_external_id IS NOT NULL GROUP BY fund_source ORDER BY fund_source"
)
# Tanpa FOR UPDATE: antrean ini hanya dikerjakan proses pemimpin (advisory lock di worker), jadi tidak ada pengambil kedua.
STOCK_VALUES = text(
    "SELECT coalesce(sum(sale_value + usage_value), 0) AS used, coalesce(sum(waste_value), 0) AS waste, coalesce(sum(rnd_value), 0) AS rnd, "
    "coalesce(sum(adjustment_value), 0) AS adjustment, coalesce(sum(unbilled_value), 0) AS unbilled FROM stock_valuations "
    "WHERE business_id = mgmt_business() AND outlet_id = :outlet AND business_day = :day"
)
PENDING = text("SELECT outlet_id, business_day FROM ledger_recompute_requests WHERE business_id = mgmt_business() ORDER BY requested_at, outlet_id, business_day LIMIT :limit")
DONE = text("DELETE FROM ledger_recompute_requests WHERE business_id = mgmt_business() AND outlet_id = :outlet AND business_day = :day")
BUSINESS = text("SELECT mgmt_business()")


@dataclass(frozen=True)
class Movement:
    """Perpindahan nilai dari akun kredit ke akun debit; nilai negatif membalik arahnya."""

    debit: str
    credit: str
    amount: Decimal
    debit_is_key: bool = True
    credit_is_key: bool = True


def source_id(business_id: str, outlet_id: str, day: date) -> str:
    return str(uuid.uuid5(DAILY_NAMESPACE, f"{business_id}:{outlet_id}:{day.isoformat()}"))


def _line(name: str, is_key: bool, outlet_id: str, pair: int, *, debit: Decimal = ZERO, credit: Decimal = ZERO) -> PostingLine:
    return PostingLine(debit=debit, credit=credit, system_key=name if is_key else None, account_id=None if is_key else name, outlet_id=outlet_id, pair=pair)


def _lines(movements: list[Movement], outlet_id: str) -> Iterator[PostingLine]:
    # Setiap perpindahan menjadi satu pasangan bernomor, supaya arus kas bisa memisahkan pasangan kas dari pasangan non-kas.
    pair = 0
    for move in movements:
        amount = money(move.amount)
        if amount == ZERO:
            continue
        debit, credit, debit_key, credit_key = (move.debit, move.credit, move.debit_is_key, move.credit_is_key)
        if amount < ZERO:
            debit, credit, debit_key, credit_key, amount = credit, debit, credit_key, debit_key, -amount
        pair += 1
        yield _line(debit, debit_key, outlet_id, pair, debit=amount)
        yield _line(credit, credit_key, outlet_id, pair, credit=amount)


def _sales(db: Session, outlet_id: str, figures: list[tuple[str, str, Decimal]]) -> list[Movement]:
    methods = {row.pos_payment_method_external_id: (row.code, row.fee_percent, row.account_id) for row in db.execute(METHODS, {"outlet": outlet_id})}
    moves: list[Movement] = []
    for figure, ref, amount in figures:
        if figure != "sale":
            continue
        code, fee_percent, chosen = methods.get(ref, ("", ZERO, None))
        # Rekening pilihan owner bila ada; selainnya bon menjadi piutang, tunai ke laci, dan metode lain ke bank dan dompet digital.
        if chosen is not None:
            account, is_key = str(chosen), False
        else:
            account, is_key = ("accounts_receivable" if not ref else ("cash_drawer" if code == CASH_METHOD_CODE else "bank")), True
        moves.append(Movement(account, "sales_revenue", amount, debit_is_key=is_key))
        fee = money(amount * Decimal(fee_percent) / HUNDRED)
        if fee != ZERO and ref and code != CASH_METHOD_CODE:
            moves.append(Movement("transaction_fee_expense", account, fee, credit_is_key=is_key))
    return moves


def _cash(figures: list[tuple[str, str, Decimal]]) -> list[Movement]:
    moves: list[Movement] = []
    for figure, _ref, amount in figures:
        # Penjualan dicatat utuh ke pendapatan per metode bayar; bagian pajak dan biaya layanan yang dipungut dipindah ke akunnya.
        if figure == "sale_tax":
            moves.append(Movement("sales_revenue", "tax_payable", amount))
        elif figure == "sale_service":
            moves.append(Movement("sales_revenue", "service_revenue", amount))
        elif figure == "overpayment":
            moves.append(Movement("bank", "other_income", amount))
        elif figure == "cash_difference":
            # Selisih positif berarti uang di laci lebih banyak dari catatan.
            moves.append(Movement("cash_drawer", "cash_difference", amount))
        elif figure == "deposit":
            moves.append(Movement("owner_cash", "cash_drawer", amount))
    return moves


def _ingredients(db: Session, outlet_id: str, day: date) -> list[Movement]:
    """Pergerakan bahan dinilai rata-rata tertimbang bergerak (keputusan 13), bukan harga master hari ini."""
    row = db.execute(STOCK_VALUES, {"outlet": outlet_id, "day": day}).one()
    return [
        Movement("cost_of_goods_sold", "inventory", row.used),
        Movement("inventory_loss_expense", "inventory", row.waste),
        Movement("research_expense", "inventory", row.rnd),
        Movement("inventory_loss_expense", "inventory", row.adjustment),
        Movement("inventory", "goods_received_unbilled", row.unbilled),
    ]


def _expenses(db: Session, business_id: str, outlet_id: str, day: date) -> list[Movement]:
    moves: list[Movement] = []
    for expense in effective_accounts(db, business_id, outlet_id, day):
        fund = FUND_ACCOUNTS.get(expense.fund_source, "cash_drawer")
        if expense.settles_payable_id is not None and expense.liability_key is not None:
            moves.append(Movement(expense.liability_key, fund, expense.amount))
        elif expense.account_id is not None:
            moves.append(Movement(expense.account_id, fund, expense.amount, debit_is_key=False))
        else:
            moves.append(Movement("other_operating_expense", fund, expense.amount))
    # Pembelian bahan melunasi barang yang sudah dicatat masuk (Barang Masuk menambah Persediaan lawan akun ini); selisihnya
    # tinggal di Barang Diterima Belum Ditagih sebagai selisih harga atau barang yang belum dibeli, bukan menambah Persediaan dua kali.
    for purchase in db.execute(PURCHASES, {"outlet": outlet_id, "day": day}):
        moves.append(Movement("goods_received_unbilled", FUND_ACCOUNTS.get(purchase.fund_source, "cash_drawer"), purchase.amount))
    return moves


def build(db: Session, business_id: str, outlet_id: str, day: date) -> PostingRequest:
    figures = [(row.figure, row.ref_external_id, Decimal(row.amount)) for row in db.execute(FIGURES, {"outlet": outlet_id, "day": day})]
    movements = _sales(db, outlet_id, figures) + _cash(figures) + _ingredients(db, outlet_id, day) + _expenses(db, business_id, outlet_id, day)
    return PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=source_id(business_id, outlet_id, day),
        revision=1,
        entry_date=day,
        lines=tuple(_lines(movements, outlet_id)),
        outlet_id=outlet_id,
        memo="Ringkasan kasir",
    )


def process_pending(db: Session, limit: int = REQUEST_BATCH) -> int:
    """Menyusun ulang jurnal hari-hari yang diminta di usaha aktif, satu transaksi per hari; mengembalikan jumlah hari yang selesai."""
    business_id = str(db.execute(BUSINESS).scalar_one())
    pending = db.execute(PENDING, {"limit": limit}).all()
    db.commit()
    done = 0
    for row in pending:
        outlet_id, day = str(row.outlet_id), row.business_day
        post_latest(db, build(db, business_id, outlet_id, day))
        db.execute(DONE, {"outlet": outlet_id, "day": day})
        db.commit()
        done += 1
    return done


# shortcut: paling banyak 20 batch per permintaan, sisanya dikerjakan panggilan berikutnya.
SETTLE_BATCHES = 20


def settle(db: Session) -> bool:
    """Menilai ulang stok lalu menyusun jurnal yang menunggu di usaha aktif; False bila masih ada sisa."""
    # Nilai stok dihitung lebih dulu, karena jurnal harian membaca nilainya.
    return all(any(process(db) == 0 for _ in range(SETTLE_BATCHES)) for process in (stock_value.process_pending, process_pending))
