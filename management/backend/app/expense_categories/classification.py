"""Memasang kategori ke pengeluaran kasir: pilihan per pengeluaran, aturan nama barang untuk pengeluaran berikutnya, dan permintaan susun ulang jurnal hari yang terkena."""

from datetime import date
from uuid import UUID

from psycopg import errors as pg_errors
from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.paging import next_token, position_after
from app.core.versioning import etag, stale
from app.expense_categories.classification_schemas import CategorySource, ClassificationOut, ClassificationWrite, ExpenseOut, ExpensePage
from app.ledger import daily
from app.ledger.recompute import BATCH_LIMIT, request_recompute
from app.payables import payments

# Rentang daftar dibatasi supaya satu halaman tidak memindai riwayat bertahun-tahun.
MAX_RANGE_DAYS = 92
CLASSIFICATION_TAKEN_CONSTRAINT = "unique_expense_classifications_business_id_pos_expense_id"
REACH = "(cardinality(CAST(:reach AS uuid[])) = 0 OR e.outlet_id = ANY(CAST(:reach AS uuid[])))"
LIST = text(
    "SELECT e.id, e.outlet_id, e.business_day, e.spent_at, e.item_name, e.amount, e.fund_source, "
    "c.category_id AS chosen_category_id, c.payable_id, c.supplier_id, c.version AS classification_version, r.category_id AS rule_category_id "
    "FROM pos_expenses e "
    "LEFT JOIN expense_classifications c ON c.business_id = e.business_id AND c.pos_expense_id = e.id "
    "LEFT JOIN expense_category_rules r ON r.business_id = e.business_id AND r.item_name_folded = e.item_name_folded "
    "WHERE e.business_id = :business AND e.deleted_at IS NULL AND e.ingredient_external_id IS NULL "
    "AND e.business_day >= :from_day AND e.business_day < :until_day AND "
    "(cardinality(CAST(:reach AS uuid[])) = 0 OR e.outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR e.outlet_id = CAST(:outlet AS uuid)) "
    "AND (NOT :uncategorized OR (c.id IS NULL AND r.id IS NULL)) "
    "AND (CAST(:after_day AS date) IS NULL OR (e.business_day, e.id) < (CAST(:after_day AS date), CAST(:after_id AS uuid))) "
    "ORDER BY e.business_day DESC, e.id DESC LIMIT :limit"
)
EXPENSE = text(
    "SELECT e.id, e.outlet_id, e.business_day, e.amount, e.item_name_folded FROM pos_expenses e "
    "WHERE e.business_id = :business AND e.id = :id AND e.deleted_at IS NULL AND e.ingredient_external_id IS NULL AND "
    "(cardinality(CAST(:reach AS uuid[])) = 0 OR e.outlet_id = ANY(CAST(:reach AS uuid[])))"
)
CATEGORY_ACTIVE = text("SELECT 1 FROM expense_categories WHERE business_id = :business AND id = :id AND archived_at IS NULL")
SUPPLIER_FITS = text("SELECT 1 FROM suppliers WHERE business_id = :business AND id = :id AND archived_at IS NULL AND (outlet_id IS NULL OR outlet_id = :outlet)")
INSERT = text(
    "INSERT INTO expense_classifications (business_id, pos_expense_id, category_id, payable_id, supplier_id, classified_by_account_id) "
    "VALUES (:business, :expense, :category, :payable, :supplier, :account) RETURNING version"
)
UPDATE = text(
    "UPDATE expense_classifications SET category_id = :category, payable_id = :payable, supplier_id = :supplier, classified_by_account_id = :account, "
    "version = version + 1, updated_at = now() WHERE business_id = :business AND pos_expense_id = :expense AND version = :version RETURNING version"
)
DELETE = text("DELETE FROM expense_classifications WHERE business_id = :business AND pos_expense_id = :expense AND version = :version RETURNING id")
EXISTS = text("SELECT 1 FROM expense_classifications WHERE business_id = :business AND pos_expense_id = :expense")
CURRENT_PAYABLE = text("SELECT payable_id FROM expense_classifications WHERE business_id = :business AND pos_expense_id = :expense")
RULE = text("SELECT category_id FROM expense_category_rules WHERE business_id = :business AND item_name_folded = :name")
UPSERT_RULE = text(
    "INSERT INTO expense_category_rules (business_id, category_id, updated_by_account_id, item_name_folded) VALUES (:business, :category, :account, :name) "
    "ON CONFLICT (business_id, item_name_folded) DO UPDATE SET category_id = excluded.category_id, updated_by_account_id = excluded.updated_by_account_id, updated_at = now()"
)
DAYS_WITH_NAME = text("SELECT DISTINCT outlet_id, business_day FROM pos_expenses WHERE business_id = :business AND item_name_folded = :name AND deleted_at IS NULL AND ingredient_external_id IS NULL")


def _source(chosen: object, rule: object, payable: object) -> CategorySource:
    if payable is not None:
        return "payable"
    if chosen is not None:
        return "chosen"
    if rule is not None:
        return "item_name"
    return "none"


def _out(row: Row[tuple[object, ...]]) -> ExpenseOut:
    source = _source(row.chosen_category_id, row.rule_category_id, row.payable_id)
    category = {"chosen": row.chosen_category_id, "item_name": row.rule_category_id}.get(source)
    return ExpenseOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        business_day=row.business_day,
        spent_at=row.spent_at,
        item_name=row.item_name,
        amount=row.amount,
        fund_source=row.fund_source,
        category_id=None if category is None else str(category),
        category_source=source,
        payable_id=None if row.payable_id is None else str(row.payable_id),
        supplier_id=None if row.supplier_id is None else str(row.supplier_id),
        classification_etag=None if row.classification_version is None else etag(row.classification_version),
    )


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, from_day: date, until_day: date, uncategorized: bool, size: int, page_token: str | None) -> ExpensePage:
    """Pengeluaran operasional kasir (bukan pembelian bahan) dari yang terbaru, dengan kategori efektifnya."""
    if not from_day < until_day or (until_day - from_day).days > MAX_RANGE_DAYS:
        raise DomainError(messages.EXPENSE_RANGE_INVALID, BAD_REQUEST, "EXPENSE_RANGE_INVALID", "until_day")
    reach = sorted(actor.outlet_ids)
    scope = f"expenses:{actor.business_id}:{outlet_id or ''}:{from_day}:{until_day}:{int(uncategorized)}:{','.join(reach)}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    rows = db.execute(
        LIST,
        {
            "business": actor.business_id,
            "reach": reach,
            "outlet": outlet_id,
            "from_day": from_day,
            "until_day": until_day,
            "uncategorized": uncategorized,
            "after_day": None if after is None else date.fromisoformat(after[0]),
            "after_id": None if after is None else after[1],
            "limit": size + 1,
        },
    ).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].business_day.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return ExpensePage(expenses=[_out(row) for row in shown], next_page_token=token)


def _expense(db: Session, actor: Actor, expense_id: UUID) -> Row[tuple[object, ...]]:
    row = db.execute(EXPENSE, {"business": actor.business_id, "id": expense_id, "reach": sorted(actor.outlet_ids)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "EXPENSE_NOT_FOUND")
    return row


def _check_choice(db: Session, actor: Actor, expense: Row[tuple[object, ...]], body: ClassificationWrite) -> None:
    if body.category_id is not None and db.execute(CATEGORY_ACTIVE, {"business": actor.business_id, "id": body.category_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "EXPENSE_CATEGORY_UNKNOWN", "category_id")
    if body.supplier_id is None:
        return
    if db.execute(SUPPLIER_FITS, {"business": actor.business_id, "id": body.supplier_id, "outlet": expense.outlet_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "SUPPLIER_UNKNOWN", "supplier_id")


def _request_days(db: Session, days: list[tuple[str, date]]) -> None:
    for start in range(0, len(days), BATCH_LIMIT):
        request_recompute(db, days[start : start + BATCH_LIMIT])


def _affected_days(db: Session, actor: Actor, expense: Row[tuple[object, ...]], body: ClassificationWrite) -> list[tuple[str, date]]:
    """Hari pengeluaran ini, ditambah semua hari bernama barang sama bila aturan namanya berubah."""
    own_day = [(str(expense.outlet_id), expense.business_day)]
    if body.category_id is None or not body.apply_to_same_name:
        return own_day
    params = {"business": actor.business_id, "name": expense.item_name_folded}
    previous = db.execute(RULE, params).scalar()
    if previous is not None and str(previous) == str(body.category_id):
        return own_day
    db.execute(UPSERT_RULE, {**params, "category": body.category_id, "account": actor.account_id})
    return [(str(row.outlet_id), row.business_day) for row in db.execute(DAYS_WITH_NAME, params)]


def _text(value: UUID | None) -> str | None:
    return None if value is None else str(value)


def _result(expense_id: UUID, body: ClassificationWrite, version: int) -> ClassificationOut:
    return ClassificationOut(expense_id=str(expense_id), category_id=_text(body.category_id), payable_id=_text(body.payable_id), supplier_id=_text(body.supplier_id), etag=etag(version))


def _resettle(db: Session, actor: Actor, expense: Row[tuple[object, ...]], previous: object, chosen: UUID | None) -> None:
    """Memindah pelunasan pengeluaran ini; hutang lama dan baru dikunci urut id supaya tidak saling menunggu (aturan 4.10.3)."""
    if previous is None and chosen is None:
        return
    for payable_id in sorted({str(value) for value in (previous, chosen) if value is not None}):
        payments.lock_payable(db, actor, payable_id)
    payments.unsettle_expense(db, actor, pos_expense_id=str(expense.id))
    if chosen is not None:
        payments.settle_from_expense(db, actor, chosen, pos_expense_id=str(expense.id), outlet_id=str(expense.outlet_id), amount=expense.amount, paid_on=expense.business_day)


def create(db: Session, actor: Actor, expense_id: UUID, body: ClassificationWrite) -> ClassificationOut:
    """Pilihan kategori pertama untuk pengeluaran ini."""
    expense = _expense(db, actor, expense_id)
    _check_choice(db, actor, expense, body)
    values = {"business": actor.business_id, "expense": expense_id, "category": body.category_id, "payable": body.payable_id, "supplier": body.supplier_id, "account": actor.account_id}
    _resettle(db, actor, expense, None, body.payable_id)
    try:
        version = db.execute(INSERT, values).scalar_one()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == CLASSIFICATION_TAKEN_CONSTRAINT:
            raise DomainError(messages.VERSION_STALE, CONFLICT, "CLASSIFICATION_EXISTS") from error
        raise
    _request_days(db, _affected_days(db, actor, expense, body))
    db.commit()
    daily.settle(db)
    return _result(expense_id, body, version)


def _stale_or_missing(db: Session, actor: Actor, expense_id: UUID) -> DomainError:
    if db.execute(EXISTS, {"business": actor.business_id, "expense": expense_id}).first() is None:
        return DomainError(messages.NOT_FOUND, NOT_FOUND, "CLASSIFICATION_NOT_FOUND")
    return stale()


def update(db: Session, actor: Actor, expense_id: UUID, version: int, body: ClassificationWrite) -> ClassificationOut:
    expense = _expense(db, actor, expense_id)
    _check_choice(db, actor, expense, body)
    values = {
        "business": actor.business_id,
        "expense": expense_id,
        "category": body.category_id,
        "payable": body.payable_id,
        "supplier": body.supplier_id,
        "account": actor.account_id,
        "version": version,
    }
    _resettle(db, actor, expense, db.execute(CURRENT_PAYABLE, {"business": actor.business_id, "expense": expense_id}).scalar(), body.payable_id)
    updated = db.execute(UPDATE, values).scalar()
    if updated is None:
        raise _stale_or_missing(db, actor, expense_id)
    _request_days(db, _affected_days(db, actor, expense, body))
    db.commit()
    daily.settle(db)
    return _result(expense_id, body, updated)


def remove(db: Session, actor: Actor, expense_id: UUID, version: int) -> None:
    """Melepas pilihan untuk pengeluaran ini; kategorinya kembali mengikuti aturan nama barang bila ada."""
    expense = _expense(db, actor, expense_id)
    _resettle(db, actor, expense, db.execute(CURRENT_PAYABLE, {"business": actor.business_id, "expense": expense_id}).scalar(), None)
    if db.execute(DELETE, {"business": actor.business_id, "expense": expense_id, "version": version}).first() is None:
        raise _stale_or_missing(db, actor, expense_id)
    _request_days(db, [(str(expense.outlet_id), expense.business_day)])
    db.commit()
    daily.settle(db)
