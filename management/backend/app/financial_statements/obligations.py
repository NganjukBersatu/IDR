"""Hutang dan Piutang: sisa tagihan per pemasok, sisa pinjaman per pemberi pinjaman, dan saldo akun hutang dan piutang lain.

Tagihan dan pinjaman dibaca dari dokumennya (sisa = nominal − pembayaran aktif). Gaji, BPJS, PPh 21, dan pajak penjualan dibaca dari saldo
buku besarnya karena tidak punya dokumen per pihak. Piutang Usaha dari bon kasir masuk jurnal harian tanpa nama pelanggan, jadi hanya saldo.
"""

from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.money import ZERO, Money
from app.ledger import queries

LIABILITY_KEYS = ("salary_payable", "social_security_payable", "employee_income_tax_payable", "tax_payable")
RECEIVABLE_KEYS = ("accounts_receivable", "employee_receivables")
BUSINESS = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
# Satu baris per pemasok (atau tanpa pemasok); sisa tiap tagihan = nominal dikurangi pembayaran yang belum dibatalkan.
BILLS = text(
    "SELECT b.supplier_id, s.name, count(*) AS open_count, sum(b.amount - paid.total) AS remaining, "
    "coalesce(sum(b.amount - paid.total) FILTER (WHERE b.due_date < :today), 0) AS overdue, min(b.due_date) AS nearest_due "
    "FROM payables b CROSS JOIN LATERAL (SELECT coalesce(sum(p.amount), 0) AS total FROM payable_payments p "
    "WHERE p.business_id = b.business_id AND p.payable_id = b.id AND p.voided_at IS NULL) paid "
    "LEFT JOIN suppliers s ON s.business_id = b.business_id AND s.id = b.supplier_id "
    "WHERE b.business_id = mgmt_business() AND b.voided_at IS NULL AND paid.total < b.amount "
    "AND (CAST(:outlet AS uuid) IS NULL OR b.outlet_id = CAST(:outlet AS uuid)) GROUP BY b.supplier_id, s.name ORDER BY min(b.due_date) NULLS LAST, s.name LIMIT 500"
)
LOANS = text(
    "SELECT n.id, n.lender, n.principal - n.paid_principal AS remaining, n.due_on FROM loans n WHERE n.business_id = mgmt_business() "
    "AND n.voided_at IS NULL AND n.paid_principal < n.principal AND (CAST(:outlet AS uuid) IS NULL OR n.outlet_id = CAST(:outlet AS uuid)) "
    "ORDER BY n.due_on NULLS LAST, n.id LIMIT 500"
)


class SupplierDebt(BaseModel):
    supplier_id: str | None
    name: str | None
    open_count: int
    remaining: Money
    overdue: Money
    nearest_due: date | None


class LoanDebt(BaseModel):
    loan_id: str
    lender: str
    remaining: Money
    due_on: date | None
    overdue: bool


class AccountBalance(BaseModel):
    account_id: str
    system_key: str
    name: str
    amount: Money


class Obligations(BaseModel):
    on: date
    suppliers: list[SupplierDebt]
    loans: list[LoanDebt]
    liabilities: list[AccountBalance]
    receivables: list[AccountBalance]
    total_debt: Money
    total_receivable: Money
    total_overdue: Money


def obligations(db: Session, *, outlet_id: str | None) -> Obligations:
    on = today(db.execute(BUSINESS).scalar_one())
    suppliers = [
        SupplierDebt(
            supplier_id=None if row.supplier_id is None else str(row.supplier_id),
            name=row.name,
            open_count=row.open_count,
            remaining=row.remaining,
            overdue=row.overdue,
            nearest_due=row.nearest_due,
        )
        for row in db.execute(BILLS, {"today": on, "outlet": outlet_id})
    ]
    loans = [
        LoanDebt(loan_id=str(row.id), lender=row.lender, remaining=row.remaining, due_on=row.due_on, overdue=row.due_on is not None and row.due_on < on)
        for row in db.execute(LOANS, {"outlet": outlet_id})
    ]
    # Saldo awal sehari setelah hari ini memuat seluruh jurnal sampai hari ini.
    day_after = on + timedelta(days=1)
    balances = queries.balances(db, start=day_after, end=day_after, outlet_id=outlet_id)
    return _assemble(on, suppliers, loans, balances)


def _assemble(on: date, suppliers: list[SupplierDebt], loans: list[LoanDebt], balances: list[queries.Balance]) -> Obligations:
    def pick(keys: tuple[str, ...], sign: int) -> list[AccountBalance]:
        rows = [
            AccountBalance(account_id=balance.account_id, system_key=balance.system_key, name=balance.name, amount=sign * balance.opening)
            for balance in balances
            if balance.system_key is not None and balance.system_key in keys and balance.opening != ZERO
        ]
        return sorted(rows, key=lambda row: keys.index(row.system_key))

    liabilities = pick(LIABILITY_KEYS, -1)
    receivables = pick(RECEIVABLE_KEYS, 1)
    total_debt: Decimal = sum((row.remaining for row in suppliers), ZERO) + sum((row.remaining for row in loans), ZERO) + sum((row.amount for row in liabilities), ZERO)
    overdue: Decimal = sum((row.overdue for row in suppliers), ZERO) + sum((row.remaining for row in loans if row.overdue), ZERO)
    return Obligations(
        on=on,
        suppliers=suppliers,
        loans=loans,
        liabilities=liabilities,
        receivables=receivables,
        total_debt=total_debt,
        total_receivable=sum((row.amount for row in receivables), ZERO),
        total_overdue=overdue,
    )
