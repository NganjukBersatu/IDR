"""Tagihan dan pembelian tempo: dicatat sebagai hutang saat dokumennya datang, dijurnal lewat buku besar, dan dikoreksi lewat revisi.

Jurnal (sumber "payable"): debit Barang Diterima Belum Ditagih untuk barang stok (persediaannya dari kartu stok kasir), atau akun
kategori / Beban Operasional Lain untuk selainnya; kredit Utang Biaya untuk tagihan, Hutang Usaha untuk pembelian.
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
from app.core.money import ZERO
from app.core.paging import next_token, position_after
from app.core.text_policy import search_key
from app.core.versioning import etag, stale
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.payables.schemas import PayableCreate, PayableOut, PayablePage, PayablePatch, PayableStatus, StatusFilter

SOURCE_TYPE = "payable"
PARTY_TYPE = "supplier"
LIABILITY_KEY = {"bill": "accrued_expenses", "purchase": "accounts_payable"}
STOCK_KEY = "goods_received_unbilled"
UNCATEGORIZED_KEY = "other_operating_expense"
# Sisa hutang dihitung dari pembayaran aktif; indeks (business_id, payable_id, paid_on, id) melayani penjumlahan per baris.
LIST = text(
    "SELECT b.id, b.kind, b.item_kind, b.outlet_id, b.supplier_id, b.category_id, b.document_date, b.due_date, b.amount, b.description, b.reference, "
    "b.voided_at, b.revision, b.version, paid.total AS paid_amount, COALESCE(b.due_date, DATE '9999-12-31') AS due_order "
    "FROM payables b CROSS JOIN LATERAL (SELECT COALESCE(sum(p.amount), 0) AS total FROM payable_payments p "
    "WHERE p.business_id = b.business_id AND p.payable_id = b.id AND p.voided_at IS NULL) paid "
    "WHERE b.business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR b.outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR b.outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:supplier AS uuid) IS NULL OR b.supplier_id = CAST(:supplier AS uuid)) "
    "AND (CAST(:kind AS text) IS NULL OR b.kind = CAST(:kind AS text)) "
    "AND (:status = 'all' OR (:status = 'void' AND b.voided_at IS NOT NULL) OR (b.voided_at IS NULL AND ((:status = 'open' AND paid.total < b.amount) "
    "OR (:status = 'paid' AND paid.total >= b.amount)))) "
    "AND (CAST(:search AS text) IS NULL OR strpos(lower(b.description), CAST(:search AS text)) > 0 OR strpos(lower(COALESCE(b.reference, '')), CAST(:search AS text)) > 0 "
    "OR EXISTS (SELECT 1 FROM suppliers s WHERE s.business_id = b.business_id AND s.id = b.supplier_id AND strpos(s.name_folded, CAST(:search AS text)) > 0)) "
    "AND (CAST(:after_due AS date) IS NULL OR (COALESCE(b.due_date, DATE '9999-12-31'), b.id) > (CAST(:after_due AS date), CAST(:after_id AS uuid))) "
    "ORDER BY COALESCE(b.due_date, DATE '9999-12-31'), b.id LIMIT :limit"
)
ONE = text(
    "SELECT b.id, b.kind, b.item_kind, b.outlet_id, b.supplier_id, b.category_id, b.document_date, b.due_date, b.amount, b.description, b.reference, "
    "b.voided_at, b.revision, b.version, (SELECT COALESCE(sum(p.amount), 0) FROM payable_payments p "
    "WHERE p.business_id = b.business_id AND p.payable_id = b.id AND p.voided_at IS NULL) AS paid_amount "
    "FROM payables b WHERE b.business_id = :business AND b.id = :id "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR b.outlet_id = ANY(CAST(:reach AS uuid[])))"
)
LOCK = text("SELECT id FROM payables WHERE business_id = :business AND id = :id FOR UPDATE")
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
SUPPLIER_FITS = text("SELECT 1 FROM suppliers WHERE business_id = :business AND id = :id AND archived_at IS NULL AND (outlet_id IS NULL OR outlet_id = :outlet)")
CATEGORY_ACCOUNT = text("SELECT ledger_account_id FROM expense_categories WHERE business_id = :business AND id = :id AND archived_at IS NULL")
INSERT = text(
    "INSERT INTO payables (business_id, outlet_id, supplier_id, category_id, created_by_account_id, document_date, due_date, amount, kind, item_kind, description, reference) "
    "VALUES (:business, :outlet, :supplier, :category, :account, :document_date, :due_date, :amount, :kind, :item_kind, :description, :reference) RETURNING id"
)
UPDATE = text(
    "UPDATE payables SET supplier_id = :supplier, category_id = :category, document_date = :document_date, due_date = :due_date, amount = :amount, "
    "description = :description, reference = :reference, revision = revision + 1, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND voided_at IS NULL RETURNING revision"
)
VOID = text("UPDATE payables SET voided_at = now(), version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id AND version = :version AND voided_at IS NULL RETURNING id")


def _status(row: Row[tuple[object, ...]]) -> PayableStatus:
    if row.voided_at is not None:
        return "void"
    if row.paid_amount >= row.amount:
        return "paid"
    return "partial" if row.paid_amount > ZERO else "unpaid"


def _out(row: Row[tuple[object, ...]]) -> PayableOut:
    paid: Decimal = row.paid_amount
    return PayableOut(
        id=str(row.id),
        kind=row.kind,
        item_kind=row.item_kind,
        outlet_id=str(row.outlet_id),
        supplier_id=None if row.supplier_id is None else str(row.supplier_id),
        category_id=None if row.category_id is None else str(row.category_id),
        document_date=row.document_date,
        due_date=row.due_date,
        amount=row.amount,
        paid_amount=paid,
        remaining_amount=max(row.amount - paid, ZERO),
        status=_status(row),
        description=row.description,
        reference=row.reference,
        etag=etag(row.version),
    )


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _row(db: Session, actor: Actor, payable_id: UUID | str) -> Row[tuple[object, ...]]:
    row = db.execute(ONE, {"business": actor.business_id, "id": payable_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYABLE_NOT_FOUND")
    return row


def list_page(
    db: Session, actor: Actor, *, status: StatusFilter, outlet_id: UUID | None, supplier_id: UUID | None, kind: str | None, search: str | None, size: int, page_token: str | None
) -> PayablePage:
    search = search_key(search)
    scope = f"payables:{actor.business_id}:{status}:{outlet_id or ''}:{supplier_id or ''}:{kind or ''}:{','.join(_reach(actor))}:{search or ''}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    rows = db.execute(
        LIST,
        {
            "business": actor.business_id,
            "reach": _reach(actor),
            "outlet": outlet_id,
            "supplier": supplier_id,
            "kind": kind,
            "status": status,
            "search": search,
            "after_due": None if after is None else date.fromisoformat(after[0]),
            "after_id": None if after is None else after[1],
            "limit": size + 1,
        },
    ).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].due_order.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return PayablePage(payables=[_out(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, payable_id: UUID) -> PayableOut:
    return _out(_row(db, actor, payable_id))


def lock(db: Session, actor: Actor, payable_id: UUID | str) -> Row[tuple[object, ...]]:
    """Mengunci hutang lalu membacanya ulang; pembayaran dan perubahan hutang selalu mengunci induk ini lebih dulu (aturan 4.10.3)."""
    _row(db, actor, payable_id)
    db.execute(LOCK, {"business": actor.business_id, "id": payable_id})
    return _row(db, actor, payable_id)


def _check_links(db: Session, actor: Actor, *, outlet_id: object, supplier_id: UUID | None) -> None:
    if supplier_id is not None and db.execute(SUPPLIER_FITS, {"business": actor.business_id, "id": supplier_id, "outlet": outlet_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "SUPPLIER_UNKNOWN", "supplier_id")


def _debit_line(db: Session, actor: Actor, *, item_kind: str, category_id: object, amount: Decimal, outlet_id: str) -> PostingLine:
    if item_kind == "stock":
        return PostingLine(debit=amount, system_key=STOCK_KEY, outlet_id=outlet_id)
    if category_id is None:
        return PostingLine(debit=amount, system_key=UNCATEGORIZED_KEY, outlet_id=outlet_id)
    account = db.execute(CATEGORY_ACCOUNT, {"business": actor.business_id, "id": category_id}).scalar()
    if account is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "EXPENSE_CATEGORY_UNKNOWN", "category_id")
    return PostingLine(debit=amount, account_id=str(account), outlet_id=outlet_id)


def _post(db: Session, actor: Actor, row: Row[tuple[object, ...]], revision: int) -> None:
    outlet_id = str(row.outlet_id)
    party = None if row.supplier_id is None else str(row.supplier_id)
    lines = (
        _debit_line(db, actor, item_kind=row.item_kind, category_id=row.category_id, amount=row.amount, outlet_id=outlet_id),
        PostingLine(credit=row.amount, system_key=LIABILITY_KEY[row.kind], outlet_id=outlet_id, party_type=None if party is None else PARTY_TYPE, party_id=party),
    )
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=str(row.id),
        revision=revision,
        entry_date=row.document_date,
        lines=lines,
        outlet_id=outlet_id,
        memo=row.description,
        created_by_account_id=actor.account_id,
    )
    post(db, request)


def create(db: Session, actor: Actor, body: PayableCreate, key: str) -> PayableOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="payables:create", payload=body, answer=PayableOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": body.outlet_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    _check_links(db, actor, outlet_id=body.outlet_id, supplier_id=body.supplier_id)
    values = {
        "business": actor.business_id,
        "outlet": body.outlet_id,
        "supplier": body.supplier_id,
        "category": body.category_id,
        "account": actor.account_id,
        "document_date": body.document_date,
        "due_date": body.due_date,
        "amount": body.amount,
        "kind": body.kind,
        "item_kind": body.item_kind,
        "description": body.description,
        "reference": body.reference,
    }
    payable_id = db.execute(INSERT, values).scalar_one()
    row = _row(db, actor, payable_id)
    _post(db, actor, row, revision=1)
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def update(db: Session, actor: Actor, payable_id: UUID, version: int, body: PayablePatch) -> PayableOut:
    """Koreksi tagihan: jurnal lama dibalik dan jurnal revisi baru ditulis; nominal tidak boleh di bawah yang sudah dibayar."""
    current = lock(db, actor, payable_id)
    if current.voided_at is not None:
        raise DomainError(messages.PAYABLE_VOIDED, CONFLICT, "PAYABLE_VOIDED")
    if current.version != version:
        raise stale()
    sent = body.model_fields_set
    for required in ("document_date", "amount", "description"):
        if required in sent and getattr(body, required) is None:
            raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", required)
    supplier_id = body.supplier_id if "supplier_id" in sent else current.supplier_id
    category_id = body.category_id if "category_id" in sent else current.category_id
    document_date = body.document_date if body.document_date is not None else current.document_date
    due_date = body.due_date if "due_date" in sent else current.due_date
    amount = body.amount if body.amount is not None else current.amount
    if current.item_kind == "stock" and category_id is not None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "category_id")
    if due_date is not None and due_date < document_date:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "due_date")
    if amount < current.paid_amount:
        raise DomainError(messages.PAYABLE_BELOW_PAID, CONFLICT, "PAYABLE_BELOW_PAID", "amount")
    if "supplier_id" in sent:
        _check_links(db, actor, outlet_id=current.outlet_id, supplier_id=body.supplier_id)
    values = {
        "business": actor.business_id,
        "id": payable_id,
        "version": version,
        "supplier": supplier_id,
        "category": category_id,
        "document_date": document_date,
        "due_date": due_date,
        "amount": amount,
        "description": body.description if body.description is not None else current.description,
        "reference": body.reference if "reference" in sent else current.reference,
    }
    revision = db.execute(UPDATE, values).scalar()
    if revision is None:
        raise stale()
    row = _row(db, actor, payable_id)
    _post(db, actor, row, revision=revision)
    db.commit()
    return _out(row)


def void(db: Session, actor: Actor, payable_id: UUID, version: int) -> PayableOut:
    """Membatalkan tagihan yang dicatat keliru; hanya bila belum ada pembayaran aktif, supaya kas tidak tergantung tanpa hutang."""
    current = lock(db, actor, payable_id)
    if current.voided_at is not None:
        return _out(current)
    if current.version != version:
        raise stale()
    if current.paid_amount > ZERO:
        raise DomainError(messages.PAYABLE_HAS_PAYMENTS, CONFLICT, "PAYABLE_HAS_PAYMENTS")
    if db.execute(VOID, {"business": actor.business_id, "id": payable_id, "version": version}).first() is None:
        raise stale()
    reverse(db, source_type=SOURCE_TYPE, source_id=str(payable_id), account_id=actor.account_id)
    db.commit()
    return _out(_row(db, actor, payable_id))
