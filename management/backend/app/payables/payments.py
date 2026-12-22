"""Pembayaran tagihan dan hutang, sekali atau dicicil; total pembayaran aktif tidak pernah melebihi nominal hutang.

Pembayaran manual dijurnal di sini (sumber "payable_payment": debit akun hutang, kredit akun kas yang dipilih). Pembayaran yang
bersumber pengeluaran kasir dijurnal posting harian, jadi di sini hanya dicatat sebagai pelunasan.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.payables import service as payables
from app.payables.schemas import FundAccountOut, PaymentCreate, PaymentList, PaymentOut

SOURCE_TYPE = "payable_payment"
# Cicilan sebanyak ini sudah tidak wajar untuk satu dokumen; batas ini juga menjaga daftar pembayaran tetap kecil tanpa halaman.
MAX_PAYMENTS = 200
LIST = text(
    "SELECT id, payable_id, paid_on, amount, source, fund_account_id, pos_expense_id, note, voided_at FROM payable_payments "
    "WHERE business_id = :business AND payable_id = :payable ORDER BY paid_on, id LIMIT :limit"
)
ONE = text(
    "SELECT id, payable_id, paid_on, amount, source, fund_account_id, pos_expense_id, note, voided_at FROM payable_payments WHERE business_id = :business AND payable_id = :payable AND id = :id"
)
ACTIVE_COUNT = text("SELECT count(*) FROM payable_payments WHERE business_id = :business AND payable_id = :payable AND voided_at IS NULL")
INSERT = text(
    "INSERT INTO payable_payments (business_id, payable_id, fund_account_id, pos_expense_id, created_by_account_id, paid_on, amount, source, note) "
    "VALUES (:business, :payable, :fund, :expense, :account, :paid_on, :amount, :source, :note) RETURNING id, payable_id, paid_on, amount, source, fund_account_id, pos_expense_id, note, voided_at"
)
UNSETTLE = text(
    "UPDATE payable_payments SET voided_at = now(), voided_by_account_id = :account, updated_at = now() WHERE business_id = mgmt_business() AND pos_expense_id = :expense AND voided_at IS NULL"
)
# Penyelarasan oleh sistem: klasifikasi, hutang yang dikunci, pengeluaran, dan pembayaran aktifnya dibaca tanpa Actor.
SETTLEMENT_TARGET = text("SELECT payable_id, classified_by_account_id FROM expense_classifications WHERE business_id = mgmt_business() AND pos_expense_id = :expense")
LOCK_PAYABLE = text(
    "SELECT b.id, b.outlet_id, b.amount, b.voided_at, (SELECT COALESCE(sum(p.amount), 0) FROM payable_payments p "
    "WHERE p.business_id = b.business_id AND p.payable_id = b.id AND p.voided_at IS NULL AND p.pos_expense_id IS DISTINCT FROM :expense) AS other_paid "
    "FROM payables b WHERE b.business_id = mgmt_business() AND b.id = :payable FOR UPDATE"
)
SETTLED_EXPENSE = text("SELECT outlet_id, business_day, amount, deleted_at, ingredient_external_id FROM pos_expenses WHERE business_id = mgmt_business() AND id = :expense")
ACTIVE_SETTLEMENT = text("SELECT id, payable_id, amount, paid_on FROM payable_payments WHERE business_id = mgmt_business() AND pos_expense_id = :expense AND voided_at IS NULL")
INSERT_SYSTEM = text(
    "INSERT INTO payable_payments (business_id, payable_id, pos_expense_id, created_by_account_id, paid_on, amount, source) "
    "VALUES (mgmt_business(), :payable, :expense, :account, :paid_on, :amount, 'pos_expense')"
)
ADJUST = text("UPDATE payable_payments SET amount = :amount, paid_on = :paid_on, updated_at = now() WHERE business_id = mgmt_business() AND id = :id")
RELEASE = text("DELETE FROM expense_classifications WHERE business_id = mgmt_business() AND pos_expense_id = :expense AND payable_id IS NOT NULL")
VOID = text(
    "UPDATE payable_payments SET voided_at = now(), voided_by_account_id = :account, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND voided_at IS NULL "
    "RETURNING id, payable_id, paid_on, amount, source, fund_account_id, pos_expense_id, note, voided_at"
)


def _out(row: Row[tuple[object, ...]]) -> PaymentOut:
    return PaymentOut(
        id=str(row.id),
        payable_id=str(row.payable_id),
        paid_on=row.paid_on,
        amount=row.amount,
        source=row.source,
        fund_account_id=None if row.fund_account_id is None else str(row.fund_account_id),
        pos_expense_id=None if row.pos_expense_id is None else str(row.pos_expense_id),
        note=row.note,
        voided=row.voided_at is not None,
    )


def fund_accounts(db: Session) -> list[FundAccountOut]:
    return [FundAccountOut(id=account_id, name=name) for account_id, name in cash_accounts(db)]


def list_for(db: Session, actor: Actor, payable_id: UUID) -> PaymentList:
    payables.get(db, actor, payable_id)
    rows = db.execute(LIST, {"business": actor.business_id, "payable": payable_id, "limit": MAX_PAYMENTS * 2}).all()
    return PaymentList(payments=[_out(row) for row in rows])


def _room_for(db: Session, actor: Actor, payable: Row[tuple[object, ...]], amount: Decimal) -> None:
    """Pemeriksaan sisa dan jumlah cicilan; pemanggil sudah memegang kunci baris hutang."""
    if payable.voided_at is not None:
        raise DomainError(messages.PAYABLE_VOIDED, CONFLICT, "PAYABLE_VOIDED")
    if amount > payable.amount - payable.paid_amount:
        raise DomainError(messages.PAYMENT_EXCEEDS_REMAINING, CONFLICT, "PAYMENT_EXCEEDS_REMAINING", "amount")
    if db.execute(ACTIVE_COUNT, {"business": actor.business_id, "payable": payable.id}).scalar_one() >= MAX_PAYMENTS:
        raise DomainError(messages.PAYMENT_LIMIT_REACHED, CONFLICT, "PAYMENT_LIMIT_REACHED")


def _liability_line(payable: Row[tuple[object, ...]], amount: Decimal) -> PostingLine:
    party = None if payable.supplier_id is None else str(payable.supplier_id)
    return PostingLine(
        debit=amount,
        system_key=payables.LIABILITY_KEY[payable.kind],
        outlet_id=str(payable.outlet_id),
        party_type=None if party is None else payables.PARTY_TYPE,
        party_id=party,
    )


def create(db: Session, actor: Actor, payable_id: UUID, body: PaymentCreate, key: str) -> PaymentOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope=f"payable_payments:create:{payable_id}", payload=body, answer=PaymentOut)
    if stored is not None:
        return stored
    payable = payables.lock(db, actor, payable_id)
    _room_for(db, actor, payable, body.amount)
    if str(body.fund_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "fund_account_id")
    values = {
        "business": actor.business_id,
        "payable": payable_id,
        "fund": body.fund_account_id,
        "expense": None,
        "account": actor.account_id,
        "paid_on": body.paid_on,
        "amount": body.amount,
        "source": "manual",
        "note": body.note,
    }
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    outlet_id = str(payable.outlet_id)
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=str(row.id),
        revision=1,
        entry_date=body.paid_on,
        lines=(_liability_line(payable, body.amount), PostingLine(credit=body.amount, account_id=str(body.fund_account_id), outlet_id=outlet_id)),
        outlet_id=outlet_id,
        memo=payable.description,
        created_by_account_id=actor.account_id,
    )
    post(db, request)
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def lock_payable(db: Session, actor: Actor, payable_id: UUID | str) -> None:
    """Pintu publik untuk pemanggil yang perlu mengunci beberapa hutang dengan urutan sendiri."""
    payables.lock(db, actor, payable_id)


def settle_from_expense(db: Session, actor: Actor, payable_id: UUID | str, *, pos_expense_id: str, outlet_id: str, amount: Decimal, paid_on: date) -> None:
    """Pengeluaran kasir ini melunasi hutang itu; jurnalnya datang dari posting harian. Pemanggil yang commit."""
    payable = payables.lock(db, actor, payable_id)
    if str(payable.outlet_id) != outlet_id:
        raise DomainError(messages.PAYABLE_OTHER_OUTLET, CONFLICT, "PAYABLE_OTHER_OUTLET", "payable_id")
    _room_for(db, actor, payable, amount)
    values = {
        "business": actor.business_id,
        "payable": payable_id,
        "fund": None,
        "expense": pos_expense_id,
        "account": actor.account_id,
        "paid_on": paid_on,
        "amount": amount,
        "source": "pos_expense",
        "note": None,
    }
    db.execute(INSERT, values)


def unsettle_expense(db: Session, actor: Actor, *, pos_expense_id: str) -> None:
    """Melepas pelunasan dari pengeluaran kasir (pilihan diganti atau dilepas). Pemanggil yang commit."""
    db.execute(UNSETTLE, {"account": actor.account_id, "expense": pos_expense_id})


def void(db: Session, actor: Actor, payable_id: UUID, payment_id: UUID) -> PaymentOut:
    """Membatalkan pembayaran manual yang keliru; pembayaran dari pengeluaran kasir dilepas dari pilihan kategori pengeluarannya."""
    payables.lock(db, actor, payable_id)
    current = db.execute(ONE, {"business": actor.business_id, "payable": payable_id, "id": payment_id}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYMENT_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    if current.source != "manual":
        raise DomainError(messages.PAYMENT_FROM_EXPENSE, CONFLICT, "PAYMENT_FROM_EXPENSE")
    row = db.execute(VOID, {"business": actor.business_id, "id": payment_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci lewat induknya dan belum dibatalkan
    reverse(db, source_type=SOURCE_TYPE, source_id=str(payment_id), account_id=actor.account_id)
    db.commit()
    return _out(row)


def sync_expense_settlement(db: Session, *, pos_expense_id: str) -> None:
    """Menyelaraskan pelunasan dengan isi pengeluaran kasir terbaru; dipanggil penarik POS di transaksi yang sama, tanpa jurnal.

    Pengeluaran dihapus atau menjadi pembelian bahan: pelunasan dibatalkan, pilihannya disimpan supaya pulih bila pengeluaran
    dikembalikan. Pindah cabang, tagihan dibatalkan, atau nominal baru melebihi sisa: pelunasan dibatalkan dan pilihannya dilepas,
    sehingga pengeluaran kembali menjadi beban biasa. Selainnya nominal dan tanggal pelunasan mengikuti pengeluaran.
    """
    params = {"expense": pos_expense_id}
    target = db.execute(SETTLEMENT_TARGET, params).first()
    active = db.execute(ACTIVE_SETTLEMENT, params).first()
    if target is None or target.payable_id is None:
        if active is not None:
            db.execute(UNSETTLE, {**params, "account": None})
        return
    payable = db.execute(LOCK_PAYABLE, {**params, "payable": target.payable_id}).first()
    expense = db.execute(SETTLED_EXPENSE, params).first()
    assert payable is not None  # foreign key klasifikasi menjamin hutangnya ada
    if expense is None or expense.deleted_at is not None or expense.ingredient_external_id is not None:
        db.execute(UNSETTLE, {**params, "account": None})
        return
    fits = payable.voided_at is None and payable.outlet_id == expense.outlet_id and expense.amount <= payable.amount - payable.other_paid
    if not fits:
        db.execute(UNSETTLE, {**params, "account": None})
        db.execute(RELEASE, params)
        return
    if active is not None and active.payable_id != target.payable_id:
        db.execute(UNSETTLE, {**params, "account": None})
        active = None
    if active is None:
        db.execute(
            INSERT_SYSTEM,
            {
                "payable": target.payable_id,
                "expense": pos_expense_id,
                "account": target.classified_by_account_id,
                "paid_on": expense.business_day,
                "amount": expense.amount,
            },
        )
        return
    if active.amount != expense.amount or active.paid_on != expense.business_day:
        db.execute(ADJUST, {"id": active.id, "amount": expense.amount, "paid_on": expense.business_day})
