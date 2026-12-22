"""Rute pembukuan: bagan akun, neraca saldo, jurnal umum, buku besar, jurnal manual, jurnal balik, dan periode."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages, workbook
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.access.scope import report_outlet
from app.core.database import get_db
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.idempotency import idempotency_key, remember, replay
from app.core.money import ZERO
from app.core.paging import next_token, page_size, position_after
from app.core.text_policy import search_key
from app.ledger import account_routes, account_service, accounts, posting, queries
from app.ledger.schemas import (
    BalanceOut,
    EntryLineOut,
    EntryOut,
    EntryPageOut,
    LedgerPageOut,
    ManualEntryIn,
    MovementOut,
    PeriodChange,
    PeriodOut,
    ReverseIn,
    TrialBalanceOut,
)

router = APIRouter(prefix="/v1/ledger", tags=["ledger"])
router.include_router(account_routes.router)

VIEW = "ledger.view"
RECORD = "ledger.record"
MANAGE_ACCOUNTS = "ledger.accounts"
CLOSE = "ledger.close"
OWNER_ACCOUNT = "owner_account"
# Rentang laporan paling panjang 5 tahun, supaya satu permintaan tetap terukur (aturan 18.4.6).
MAX_RANGE_DAYS = 366 * 5

PERIODS = text("SELECT month_start, closed_at IS NOT NULL AS closed FROM ledger_periods WHERE business_id = mgmt_business() ORDER BY month_start DESC LIMIT 60")
SET_PERIOD = text(
    "INSERT INTO ledger_periods (business_id, month_start, closed_at, closed_by_account_id) VALUES (mgmt_business(), :month, "
    "CASE WHEN :closed THEN now() END, CASE WHEN :closed THEN CAST(:account AS uuid) END) "
    "ON CONFLICT (business_id, month_start) DO UPDATE SET closed_at = excluded.closed_at, closed_by_account_id = excluded.closed_by_account_id"
)
BUSINESS_NAME = text("SELECT name FROM businesses WHERE id = mgmt_business()")
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = mgmt_business() AND id = :id")


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _range(start: date, end: date) -> None:
    if end <= start or (end - start).days > MAX_RANGE_DAYS:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "RANGE_INVALID", field="end")


@router.get("/trial-balance")
def trial_balance(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> TrialBalanceOut:
    _no_store(response)
    _range(start, end)
    rows = queries.balances(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    shown = [row for row in rows if not row.archived or row.opening or row.debit or row.credit]
    return TrialBalanceOut(
        start=start,
        end=end,
        rows=[
            BalanceOut.model_validate(
                {"account_id": row.account_id, "code": row.code, "name": row.name, "kind": row.kind, "opening": row.opening, "debit": row.debit, "credit": row.credit, "closing": row.closing}
            )
            for row in shown
        ],
        total_debit=sum((row.debit for row in shown), ZERO),
        total_credit=sum((row.credit for row in shown), ZERO),
    )


@router.get("/accounts/{account_id}/movements")
def account_ledger(
    response: Response,
    account_id: uuid.UUID,
    start: date,
    end: date,
    outlet_id: uuid.UUID | None = None,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> LedgerPageOut:
    """Buku besar satu akun dengan saldo berjalan; posisi dan saldo terakhir dibawa token halaman yang ditandatangani."""
    _no_store(response)
    _range(start, end)
    outlet = report_outlet(actor, outlet_id)
    row = db.execute(account_service.ONE, {"id": str(account_id)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ACCOUNT_NOT_FOUND")
    scope = f"ledger:{actor.business_id}:{account_id}:{start}:{end}:{outlet}"
    position = position_after(page_token, scope)
    opening = queries.opening_balance(db, account_id=str(account_id), start=start, outlet_id=outlet)
    running = Decimal(position[2]) if position else opening
    after = (date.fromisoformat(position[0]), position[1]) if position else None
    limit = page_size(size)
    found = queries.movements(db, account_id=str(account_id), start=start, end=end, outlet_id=outlet, after=after, limit=limit + 1)
    rows: list[MovementOut] = []
    for line in found[:limit]:
        running += line.debit - line.credit
        rows.append(
            MovementOut(
                entry_id=line.entry_id, entry_date=line.entry_date, memo=line.memo, source_type=line.source_type, reversal=line.reversal, debit=line.debit, credit=line.credit, running_balance=running
            )
        )
    token = next_token(scope, [found[limit - 1].entry_date.isoformat(), found[limit - 1].line_id, f"{running:.2f}"]) if len(found) > limit else None
    return LedgerPageOut(account=account_service.to_out(row), opening=opening, rows=rows, next_page_token=token)


def _export(db: Session, table: workbook.Table, stem: str, file_format: workbook.FileFormat) -> Response:
    try:
        return workbook.table_file(table, db.execute(BUSINESS_NAME).scalar_one(), file_format, stem)
    except workbook.TooManyRows:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "EXPORT_TOO_LARGE", field="end") from None


@router.get("/trial-balance/export")
def export_trial_balance(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    rows = [row for row in queries.balances(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id)) if not row.archived or row.opening or row.debit or row.credit]
    lines = [workbook.Line((row.code, row.name, row.opening, row.debit, row.credit, row.closing)) for row in rows]
    lines.append(workbook.Line(("Total", None, None, sum((row.debit for row in rows), ZERO), sum((row.credit for row in rows), ZERO), None), bold=True))
    header = ("Kode", "Akun", "Saldo awal", "Debit", "Kredit", "Saldo akhir")
    table = workbook.Table("Neraca Saldo", "Neraca Saldo", workbook.period(start, end), header, lines, (10, 40, 20, 20, 20, 20), frozenset({3, 4, 5, 6}))
    return _export(db, table, f"neraca-saldo-{start:%Y%m%d}-{(end - timedelta(days=1)):%Y%m%d}", file_format)


@router.get("/accounts/{account_id}/movements/export")
def export_account_ledger(
    account_id: uuid.UUID, start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    outlet = report_outlet(actor, outlet_id)
    row = db.execute(account_service.ONE, {"id": str(account_id)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ACCOUNT_NOT_FOUND")
    running = queries.opening_balance(db, account_id=str(account_id), start=start, outlet_id=outlet)
    lines = [workbook.Line(("Saldo awal", None, None, None, running), bold=True)]
    # Satu baris lebih dari batas, supaya rentang yang terlalu panjang ditolak, bukan terpotong diam-diam.
    for line in queries.movements(db, account_id=str(account_id), start=start, end=end, outlet_id=outlet, after=None, limit=workbook.MAX_ROWS + 1):
        running += line.debit - line.credit
        lines.append(workbook.Line((line.entry_date, line.memo, line.debit, line.credit, running)))
    account = account_service.to_out(row)
    header = ("Tanggal", "Keterangan", "Debit", "Kredit", "Saldo")
    table = workbook.Table("Buku Besar", f"Buku Besar {account.code} {account.name}", workbook.period(start, end), header, lines, (14, 48, 20, 20, 20), frozenset({3, 4, 5}))
    return _export(db, table, f"buku-besar-{account.code}-{start:%Y%m%d}-{(end - timedelta(days=1)):%Y%m%d}", file_format)


# Satu jurnal rata-rata dua sampai empat baris, jadi batas ini menjaga berkas tetap di bawah batas baris ekspor.
MAX_EXPORT_ENTRIES = 1500


@router.get("/journals/export")
def export_journals(
    start: date,
    end: date,
    outlet_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=100),
    file_format: workbook.FileFormat = "xlsx",
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> Response:
    _range(start, end)
    found = queries.entries(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id), search=search_key(q), before=None, limit=MAX_EXPORT_ENTRIES + 1)
    if len(found) > MAX_EXPORT_ENTRIES:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "EXPORT_TOO_LARGE", field="end")
    lines = [workbook.Line((entry.entry_date, entry.memo, line.account_code, line.account_name, line.debit, line.credit)) for entry in found for line in entry.lines]
    header = ("Tanggal", "Keterangan", "Kode", "Akun", "Debit", "Kredit")
    table = workbook.Table("Jurnal Umum", "Jurnal Umum", workbook.period(start, end), header, lines, (14, 48, 10, 36, 20, 20), frozenset({5, 6}))
    return _export(db, table, f"jurnal-{start:%Y%m%d}-{(end - timedelta(days=1)):%Y%m%d}", file_format)


def _entry_out(entry: queries.Entry) -> EntryOut:
    return EntryOut(
        id=entry.id,
        entry_date=entry.entry_date,
        original_date=entry.original_date,
        source_type=entry.source_type,
        revision=entry.revision,
        memo=entry.memo,
        outlet_id=entry.outlet_id,
        reverses_entry_id=entry.reverses_entry_id,
        reversed=entry.reversed,
        lines=[
            EntryLineOut(account_id=line.account_id, account_code=line.account_code, account_name=line.account_name, outlet_id=line.outlet_id, debit=line.debit, credit=line.credit)
            for line in entry.lines
        ],
    )


@router.get("/journals")
def journals(
    response: Response,
    start: date,
    end: date,
    outlet_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=100),
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> EntryPageOut:
    _no_store(response)
    _range(start, end)
    outlet = report_outlet(actor, outlet_id)
    search = search_key(q)
    scope = f"journals:{actor.business_id}:{start}:{end}:{outlet}:{search or ''}"
    position = position_after(page_token, scope)
    before = (date.fromisoformat(position[0]), position[1]) if position else None
    limit = page_size(size)
    found = queries.entries(db, start=start, end=end, outlet_id=outlet, search=search, before=before, limit=limit + 1)
    token = next_token(scope, [found[limit - 1].entry_date.isoformat(), found[limit - 1].id]) if len(found) > limit else None
    return EntryPageOut(rows=[_entry_out(entry) for entry in found[:limit]], next_page_token=token)


def _one_entry(db: Session, entry_id: str) -> EntryOut:
    day = db.execute(text("SELECT entry_date FROM journal_entries WHERE business_id = mgmt_business() AND id = :id"), {"id": entry_id}).scalar_one()
    for entry in queries.entries(db, start=day, end=day + timedelta(days=1), outlet_id=None, search=None, before=None, limit=500):
        if entry.id == entry_id:
            return _entry_out(entry)
    raise DomainError(messages.NOT_FOUND, NOT_FOUND, "JOURNAL_NOT_FOUND")


@router.get("/journals/{entry_id}")
def journal(entry_id: uuid.UUID, response: Response, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> EntryOut:
    """Satu jurnal beserta barisnya; akun yang dibatasi cabang hanya membuka jurnal cabangnya, sama seperti di daftar."""
    _no_store(response)
    head = db.execute(text("SELECT outlet_id FROM journal_entries WHERE business_id = mgmt_business() AND id = :id"), {"id": str(entry_id)}).first()
    hidden = head is not None and bool(actor.outlet_ids) and (head.outlet_id is None or not actor.reaches_outlet(str(head.outlet_id)))
    if head is None or hidden:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "JOURNAL_NOT_FOUND")
    return _one_entry(db, str(entry_id))


@router.post("/journals", status_code=201)
def record_journal(body: ManualEntryIn, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> EntryOut:
    """Jurnal manual: semua akun milik usaha ini dan belum diarsipkan; bulan tutup buku dipindah ke bulan terbuka pertama."""
    stored = replay(db, account_id=actor.account_id, key=key, scope="ledger.journal", payload=body, answer=EntryOut)
    if stored is not None:
        return stored
    outlet = report_outlet(actor, body.outlet_id)
    if outlet is not None and db.execute(OUTLET_EXISTS, {"id": outlet}).first() is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "OUTLET_NOT_FOUND", field="outlet_id")
    if body.replaces_id is not None:
        _reverse_manual(db, actor, body.replaces_id, "")
    try:
        entry_id = posting.post(
            db,
            posting.PostingRequest(
                source_type=posting.MANUAL,
                source_id=str(uuid.uuid4()),
                revision=1,
                entry_date=body.entry_date,
                lines=tuple(posting.PostingLine(debit=line.debit, credit=line.credit, account_id=str(line.account_id), outlet_id=outlet) for line in body.lines),
                outlet_id=outlet,
                memo=body.memo.strip(),
                created_by_account_id=actor.account_id,
            ),
        )
    except (posting.PostingInvalidError, accounts.UnknownAccountError) as error:
        db.rollback()
        raise DomainError(messages.JOURNAL_INVALID, BAD_REQUEST, "JOURNAL_INVALID") from error
    result = _one_entry(db, entry_id)
    remember(db, key=key, result=result)
    db.commit()
    return result


def _reverse_manual(db: Session, actor: Actor, entry_id: uuid.UUID, memo: str) -> str:
    """Hanya jurnal manual yang dibalik dari layar; jurnal otomatis dibetulkan di sumbernya (kasir, tagihan, gaji)."""
    source = db.execute(text("SELECT source_type FROM journal_entries WHERE business_id = mgmt_business() AND id = :id"), {"id": str(entry_id)}).scalar()
    if source is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "JOURNAL_NOT_FOUND")
    if source != posting.MANUAL:
        raise DomainError(messages.JOURNAL_AUTOMATIC, CONFLICT, "JOURNAL_AUTOMATIC")
    return posting.reverse_entry(db, entry_id=str(entry_id), account_id=actor.account_id, memo=memo)


@router.post("/journals/{entry_id}:reverse", status_code=201)
def reverse_journal(entry_id: uuid.UUID, body: ReverseIn, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> EntryOut:
    result = _one_entry(db, _reverse_manual(db, actor, entry_id, body.memo.strip()))
    db.commit()
    return result


@router.get("/periods")
def periods(response: Response, _: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> list[PeriodOut]:
    _no_store(response)
    return [PeriodOut(month_start=row.month_start, closed=row.closed) for row in db.execute(PERIODS)]


@router.put("/periods")
def change_period(body: PeriodChange, actor: Actor = Depends(requires(CLOSE)), db: Session = Depends(get_db)) -> PeriodOut:
    if body.month_start.day != 1:
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "MONTH_START_INVALID", field="month_start")
    db.execute(SET_PERIOD, {"month": body.month_start, "closed": body.closed, "account": actor.account_id})
    db.commit()
    return PeriodOut(month_start=body.month_start, closed=body.closed)
