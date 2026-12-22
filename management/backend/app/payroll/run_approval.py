"""Persetujuan dan pembatalan penyusunan gaji beserta jurnalnya, satu jurnal per penyusunan di cabangnya.

Jurnal disetujui: debit Beban Gaji (seluruh penghasilan); kredit Hutang Gaji (gaji bersih), akun tiap potongan,
serta Beban Gaji untuk potongan tidak masuk dan denda terlambat.
"""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import CONFLICT, DomainError
from app.core.money import ZERO
from app.core.versioning import stale
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.payroll import runs
from app.payroll.calculation import SALARY_REDUCTION_CODES
from app.payroll.run_schemas import RunOut

SOURCE_TYPE = "payroll_run"
SALARY_EXPENSE = "salary_expense"
TOTALS = text("SELECT count(*) AS lines, count(*) FILTER (WHERE cardinality(l.missing) > 0) AS incomplete FROM payroll_run_lines l WHERE l.business_id = :business AND l.run_id = :run")
# Jumlah per jenis baris untuk seluruh slip penyusunan ini; satu query, bukan per karyawan.
SUMS = text(
    "SELECT i.kind, i.code, i.deduction_account, sum(i.amount) AS amount FROM payroll_run_items i "
    "JOIN payroll_run_lines l ON l.business_id = i.business_id AND l.id = i.line_id "
    "WHERE i.business_id = :business AND l.run_id = :run GROUP BY i.kind, i.code, i.deduction_account"
)
APPROVE = text(
    "UPDATE payroll_runs SET status = 'approved', approved_at = now(), approved_by_account_id = :account, version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id"
)
VOID = text("UPDATE payroll_runs SET status = 'voided', voided_at = now(), voided_by_account_id = :account, version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id")


def _signed(system_key: str, amount: Decimal, outlet_id: str, *, normal_credit: bool) -> PostingLine | None:
    """Baris jurnal di sisi normalnya; nilai negatif pindah ke sisi lawan."""
    if amount == ZERO:
        return None
    credit = (amount > ZERO) == normal_credit
    return PostingLine(debit=ZERO if credit else abs(amount), credit=abs(amount) if credit else ZERO, system_key=system_key, outlet_id=outlet_id)


def _lines(db: Session, actor: Actor, run_id: str, outlet_id: str) -> tuple[PostingLine, ...]:
    earnings = reduction = net = ZERO
    deduction_accounts: dict[str, Decimal] = {}
    for row in db.execute(SUMS, {"business": actor.business_id, "run": run_id}):
        amount: Decimal = row.amount
        if row.kind == "earning":
            earnings += amount
            net += amount
            continue
        net -= amount
        if row.code in SALARY_REDUCTION_CODES:
            reduction += amount
        elif row.deduction_account is not None:
            deduction_accounts[row.deduction_account] = deduction_accounts.get(row.deduction_account, ZERO) + amount
        else:
            raise ValueError(f"potongan tanpa akun: {row.code}")
    candidates = (
        _signed(SALARY_EXPENSE, earnings, outlet_id, normal_credit=False),
        _signed(SALARY_EXPENSE, reduction, outlet_id, normal_credit=True),
        *(_signed(key, amount, outlet_id, normal_credit=True) for key, amount in sorted(deduction_accounts.items())),
        _signed("salary_payable", net, outlet_id, normal_credit=True),
    )
    return tuple(line for line in candidates if line is not None)


def approve(db: Session, actor: Actor, run_id: UUID, version: int) -> RunOut:
    current = runs.lock(db, actor, run_id)
    if current.version != version:
        raise stale()
    if current.status != "draft":
        raise DomainError(messages.PAYROLL_RUN_NOT_DRAFT, CONFLICT, "PAYROLL_RUN_NOT_DRAFT")
    totals = db.execute(TOTALS, {"business": actor.business_id, "run": current.id}).one()
    if totals.lines == 0:
        raise DomainError(messages.PAYROLL_RUN_EMPTY, CONFLICT, "PAYROLL_RUN_EMPTY")
    if totals.incomplete > 0:
        raise DomainError(messages.PAYROLL_RUN_INCOMPLETE, CONFLICT, "PAYROLL_RUN_INCOMPLETE")
    outlet_id = str(current.outlet_id)
    lines = _lines(db, actor, str(current.id), outlet_id)
    if lines:
        request = PostingRequest(
            source_type=SOURCE_TYPE,
            source_id=str(current.id),
            revision=1,
            entry_date=current.period_end,
            lines=lines,
            outlet_id=outlet_id,
            memo=f"Gaji {current.period_start:%d-%m-%Y} s.d. {current.period_end:%d-%m-%Y}",
            created_by_account_id=actor.account_id,
        )
        post(db, request)
    db.execute(APPROVE, {"business": actor.business_id, "id": current.id, "account": actor.account_id})
    db.commit()
    return runs.get(db, actor, run_id)


def void(db: Session, actor: Actor, run_id: UUID, version: int) -> RunOut:
    """Draf langsung dibatalkan; penyusunan yang disetujui hanya bila belum ada pembayaran aktif, lalu jurnalnya dibalik."""
    current = runs.lock(db, actor, run_id)
    if current.version != version:
        raise stale()
    if current.status == "voided":
        return runs.get(db, actor, run_id)
    if current.paid_amount > ZERO:
        raise DomainError(messages.PAYROLL_RUN_HAS_PAYMENTS, CONFLICT, "PAYROLL_RUN_HAS_PAYMENTS")
    if current.status == "approved":
        reverse(db, source_type=SOURCE_TYPE, source_id=str(current.id), account_id=actor.account_id)
    db.execute(VOID, {"business": actor.business_id, "id": current.id, "account": actor.account_id})
    db.commit()
    return runs.get(db, actor, run_id)
