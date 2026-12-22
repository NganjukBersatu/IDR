"""Aset tetap: pembelian (debit Aset Tetap, kredit kas), penyusutan garis lurus per bulan, dan pelepasan.

Penyusutan dibukukan satu jurnal per cabang per bulan yang sudah lewat (sumber "depreciation"), disusun ulang dari semua aset
cabang itu setiap kali ada aset yang berubah, sehingga aset yang dibatalkan atau dilepas otomatis keluar dari bulan berikutnya.
Aset lama dari Saldo Awal tidak punya jurnal perolehan; penyusutannya mulai bulan setelah tanggal saldo awal.
"""

import uuid
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import clock, messages
from app.core.access.actor import Actor
from app.core.clock import today
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.money import ZERO
from app.core.paging import next_token, position_after
from app.core.versioning import etag, stale
from app.fixed_assets import schedule
from app.fixed_assets.schedule import Plan
from app.fixed_assets.schemas import AssetCreate, AssetDispose, AssetOut, AssetPage
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, post_latest, reverse
from app.opening_balances import service as opening_balances

ASSET_SOURCE = "fixed_asset"
DEPRECIATION_SOURCE = "depreciation"
ASSET_KEY = "fixed_assets"
ACCUMULATED_KEY = "accumulated_depreciation"
EXPENSE_KEY = "depreciation_expense"
GAIN_KEY = "other_income"
LOSS_KEY = "asset_disposal_loss"
SOURCE_NAMESPACE = uuid.UUID("3e0d5a3c-7b1f-4c2e-9f4a-8d6b2a1c5e70")
# Batas aset per cabang yang disusun ulang dalam satu permintaan; usaha kecil-menengah jauh di bawahnya.
MAX_ASSETS_PER_OUTLET = 2000
TIME_ZONE = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = mgmt_business() AND id = :outlet AND archived_at IS NULL")
LIST = text(
    "SELECT id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version "
    "FROM fixed_assets WHERE business_id = mgmt_business() "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "AND (:include_voided OR voided_at IS NULL) "
    "AND (CAST(:after_on AS date) IS NULL OR (in_service_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) "
    "ORDER BY in_service_on DESC, id DESC LIMIT :limit"
)
ONE = text(
    "SELECT id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version "
    "FROM fixed_assets WHERE business_id = mgmt_business() AND id = :id "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
LOCK = text(
    "SELECT id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version "
    "FROM fixed_assets WHERE business_id = mgmt_business() AND id = :id "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) FOR UPDATE"
)
INSERT = text(
    "INSERT INTO fixed_assets (business_id, outlet_id, cash_account_id, created_by_account_id, in_service_on, depreciation_from, cost, salvage_value, "
    "accumulated_before, useful_life_months, acquisition, category, name) VALUES (mgmt_business(), :outlet, :cash, :account, :in_service_on, "
    ":depreciation_from, :cost, :salvage_value, :accumulated_before, :useful_life_months, :acquisition, :category, :name) "
    "RETURNING id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version"
)
VOID = text(
    "UPDATE fixed_assets SET voided_at = now(), voided_by_account_id = :account, version = version + 1, updated_at = now() WHERE business_id = mgmt_business() AND id = :id "
    "RETURNING id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version"
)
DISPOSE = text(
    "UPDATE fixed_assets SET disposed_on = :disposed_on, disposal_proceeds = :proceeds, disposal_cash_account_id = :cash, disposed_by_account_id = :account, "
    "version = version + 1, updated_at = now() WHERE business_id = mgmt_business() AND id = :id "
    "RETURNING id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version"
)
OUTLET_ASSETS = text(
    "SELECT id, outlet_id, name, category, acquisition, cost, salvage_value, accumulated_before, useful_life_months, in_service_on, depreciation_from, "
    "depreciated_through, cash_account_id, disposed_on, disposal_proceeds, voided_at, version "
    "FROM fixed_assets WHERE business_id = mgmt_business() AND outlet_id = :outlet AND voided_at IS NULL ORDER BY id LIMIT :limit"
)
MARK_BOOKED = text(
    "UPDATE fixed_assets SET depreciated_through = :month WHERE business_id = mgmt_business() AND outlet_id = :outlet AND voided_at IS NULL AND depreciated_through IS DISTINCT FROM :month"
)
# Cabang yang punya aset aktif belum dibukukan sampai bulan lalu, beserta bulan paling awal yang perlu disusun.
DUE = text(
    "SELECT outlet_id, min(COALESCE(CAST(depreciated_through + interval '1 month' AS date), depreciation_from)) AS start FROM fixed_assets "
    "WHERE business_id = mgmt_business() AND voided_at IS NULL AND (depreciated_through IS NULL OR depreciated_through < :month) "
    "GROUP BY outlet_id ORDER BY outlet_id"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _plan(row: Row[tuple[object, ...]]) -> Plan:
    return Plan(row.in_service_on, row.depreciation_from, row.useful_life_months, row.cost, row.salvage_value, row.accumulated_before)


def _depreciation_end(row: Row[tuple[object, ...]]) -> date | None:
    """Bulan terakhir yang boleh disusutkan: bulan sebelum bulan pelepasan, atau tanpa batas bila belum dilepas."""
    return None if row.disposed_on is None else clock.add_months(clock.month_start(row.disposed_on), -1)


def _booked(row: Row[tuple[object, ...]]) -> Decimal:
    through = row.depreciated_through
    end = _depreciation_end(row)
    if through is not None and end is not None:
        through = min(through, end)
    return row.accumulated_before + schedule.booked_through(_plan(row), through)


def _out(row: Row[tuple[object, ...]]) -> AssetOut:
    accumulated = _booked(row)
    return AssetOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        name=row.name,
        category=row.category,
        acquisition=row.acquisition,
        cost=row.cost,
        salvage_value=row.salvage_value,
        useful_life_months=row.useful_life_months,
        in_service_on=row.in_service_on,
        cash_account_id=None if row.cash_account_id is None else str(row.cash_account_id),
        accumulated_depreciation=accumulated,
        accumulated_before=row.accumulated_before,
        book_value=row.cost - accumulated,
        monthly_depreciation=schedule.regular_amount(_plan(row)),
        disposed_on=row.disposed_on,
        disposal_proceeds=row.disposal_proceeds,
        voided=row.voided_at is not None,
        etag=etag(row.version),
    )


def _last_closed_month(db: Session) -> date:
    return clock.add_months(clock.month_start(today(db.execute(TIME_ZONE).scalar_one())), -1)


def _depreciation_source(outlet_id: str, month: date) -> str:
    return str(uuid.uuid5(SOURCE_NAMESPACE, f"{outlet_id}:{month.isoformat()}"))


def _disposal_source(asset_id: str) -> str:
    return str(uuid.uuid5(SOURCE_NAMESPACE, f"{asset_id}:disposal"))


def _rebook(db: Session, outlet_id: str, start: date, account_id: str | None) -> None:
    """Menyusun ulang jurnal penyusutan cabang dari bulan start sampai bulan lalu; bulan yang isinya tidak berubah tidak ditulis ulang."""
    last = _last_closed_month(db)
    assets = db.execute(OUTLET_ASSETS, {"outlet": outlet_id, "limit": MAX_ASSETS_PER_OUTLET + 1}).all()
    if len(assets) > MAX_ASSETS_PER_OUTLET:
        raise DomainError(messages.FIXED_ASSET_LIMIT_REACHED, CONFLICT, "FIXED_ASSET_LIMIT_REACHED")
    plans = [(_plan(row), _depreciation_end(row)) for row in assets]
    month = clock.month_start(start)
    while month <= last:
        total = sum((schedule.amount_for(plan, month) for plan, end in plans if end is None or month <= end), ZERO)
        lines = (
            ()
            if total == ZERO
            else (
                PostingLine(debit=total, system_key=EXPENSE_KEY, outlet_id=outlet_id),
                PostingLine(credit=total, system_key=ACCUMULATED_KEY, outlet_id=outlet_id),
            )
        )
        entry_date = _month_end(month)
        request = PostingRequest(DEPRECIATION_SOURCE, _depreciation_source(outlet_id, month), 1, entry_date, lines, outlet_id, "Penyusutan aset tetap", account_id)
        post_latest(db, request)
        month = clock.add_months(month, 1)
    db.execute(MARK_BOOKED, {"outlet": outlet_id, "month": last})


def _month_end(month: date) -> date:
    return date.fromordinal(clock.add_months(month, 1).toordinal() - 1)


def book_due(db: Session) -> None:
    """Dipanggil proses latar untuk usaha yang sedang aktif: membukukan penyusutan bulan yang sudah lewat. Pemanggil yang commit."""
    last = _last_closed_month(db)
    for row in db.execute(DUE, {"month": last}).all():
        _rebook(db, str(row.outlet_id), row.start, None)


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_voided: bool, size: int, page_token: str | None) -> AssetPage:
    scope = f"fixed_assets:{actor.business_id}:{outlet_id or ''}:{include_voided}:{','.join(_reach(actor))}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    values = {
        "reach": _reach(actor),
        "outlet": outlet_id,
        "include_voided": include_voided,
        "after_on": None if after is None else date.fromisoformat(after[0]),
        "after_id": None if after is None else after[1],
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].in_service_on.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return AssetPage(assets=[_out(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, asset_id: UUID) -> AssetOut:
    row = db.execute(ONE, {"id": asset_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "FIXED_ASSET_NOT_FOUND")
    return _out(row)


def _lock(db: Session, actor: Actor, asset_id: UUID) -> Row[tuple[object, ...]]:
    row = db.execute(LOCK, {"id": asset_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "FIXED_ASSET_NOT_FOUND")
    return row


def _check_cash(db: Session, cash_account_id: UUID, field: str) -> None:
    if str(cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", field)


def _depreciation_from(db: Session, body: AssetCreate) -> date:
    """Pembelian mulai disusutkan bulan dipakai; aset lama mulai bulan setelah tanggal saldo awal."""
    opening_on = opening_balances.get(db).opening_on
    if body.cash_account_id is not None:
        if opening_on is not None and body.in_service_on <= opening_on:
            raise DomainError(messages.FIXED_ASSET_BEFORE_OPENING, BAD_REQUEST, "FIXED_ASSET_BEFORE_OPENING", "in_service_on")
        return clock.month_start(body.in_service_on)
    if opening_on is None:
        raise DomainError(messages.FIXED_ASSET_OPENING_MISSING, CONFLICT, "FIXED_ASSET_OPENING_MISSING")
    if body.in_service_on > opening_on:
        raise DomainError(messages.FIXED_ASSET_AFTER_OPENING, BAD_REQUEST, "FIXED_ASSET_AFTER_OPENING", "in_service_on")
    return clock.add_months(clock.month_start(opening_on), 1)


def create(db: Session, actor: Actor, body: AssetCreate, key: str) -> AssetOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="fixed_assets:create", payload=body, answer=AssetOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if body.in_service_on > today(db.execute(TIME_ZONE).scalar_one()):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "in_service_on")
    if body.cash_account_id is not None:
        _check_cash(db, body.cash_account_id, "cash_account_id")
    depreciation_from = _depreciation_from(db, body)
    values = {
        "outlet": outlet,
        "cash": body.cash_account_id,
        "account": actor.account_id,
        "in_service_on": body.in_service_on,
        "depreciation_from": depreciation_from,
        "cost": body.cost,
        "salvage_value": body.salvage_value,
        "accumulated_before": body.accumulated_before,
        "useful_life_months": body.useful_life_months,
        "acquisition": "opening" if body.cash_account_id is None else "purchase",
        "category": body.category,
        "name": body.name,
    }
    if body.replaces_id is not None:
        _cancel(db, actor, body.replaces_id, None)
    row = db.execute(INSERT, values).one()
    if body.cash_account_id is not None:
        lines = (
            PostingLine(debit=body.cost, system_key=ASSET_KEY, outlet_id=outlet),
            PostingLine(credit=body.cost, account_id=str(body.cash_account_id), outlet_id=outlet),
        )
        post(db, PostingRequest(ASSET_SOURCE, str(row.id), 1, body.in_service_on, lines, outlet, "Pembelian aset " + body.name, actor.account_id))
    _rebook(db, outlet, depreciation_from, actor.account_id)
    result = get(db, actor, UUID(str(row.id)))
    remember(db, key=key, result=result)
    db.commit()
    return result


def dispose(db: Session, actor: Actor, asset_id: UUID, body: AssetDispose, version: int) -> AssetOut:
    """Melepas aset (dijual, rusak, atau dibuang): penyusutan berhenti di bulan sebelumnya, sisa nilai buku menjadi laba atau rugi."""
    current = _lock(db, actor, asset_id)
    if current.version != version:
        raise stale()
    if current.voided_at is not None or current.disposed_on is not None:
        raise DomainError(messages.FIXED_ASSET_CLOSED, CONFLICT, "FIXED_ASSET_CLOSED")
    if body.disposed_on < current.in_service_on or body.disposed_on > today(db.execute(TIME_ZONE).scalar_one()):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "disposed_on")
    if body.cash_account_id is not None:
        _check_cash(db, body.cash_account_id, "cash_account_id")
    values = {"id": current.id, "disposed_on": body.disposed_on, "proceeds": body.proceeds, "cash": body.cash_account_id, "account": actor.account_id}
    row = db.execute(DISPOSE, values).one()
    outlet = str(row.outlet_id)
    _rebook(db, outlet, row.depreciation_from, actor.account_id)
    accumulated = row.accumulated_before + schedule.booked_through(_plan(row), _depreciation_end(row))
    result = body.proceeds + accumulated - row.cost
    remaining_cost = row.cost - body.proceeds
    cash = None if body.cash_account_id is None else str(body.cash_account_id)
    # Pasangan 1: uang hasil penjualan melawan Aset Tetap (dibaca arus kas); pasangan 2: sisa harga, akumulasi, dan laba atau rugi.
    amounts = (
        (1, body.proceeds, ZERO, cash, None),
        (1, ZERO, body.proceeds, None, ASSET_KEY),
        (2, accumulated, ZERO, None, ACCUMULATED_KEY),
        (2, ZERO, remaining_cost, None, ASSET_KEY) if remaining_cost > ZERO else (2, -remaining_cost, ZERO, None, ASSET_KEY),
        (2, ZERO, result, None, GAIN_KEY) if result > ZERO else (2, -result, ZERO, None, LOSS_KEY),
    )
    lines = tuple(
        PostingLine(debit=debit, credit=credit, account_id=account, system_key=system_key, outlet_id=outlet, pair=pair)
        for pair, debit, credit, account, system_key in amounts
        if debit > ZERO or credit > ZERO
    )
    post(db, PostingRequest(ASSET_SOURCE, _disposal_source(str(row.id)), 1, body.disposed_on, lines, outlet, "Pelepasan aset " + row.name, actor.account_id))
    db.commit()
    return get(db, actor, asset_id)


def _cancel(db: Session, actor: Actor, asset_id: UUID, version: int | None) -> AssetOut:
    """Tanpa versi berarti pembetulan: aset digantikan catatan baru dalam transaksi yang sama."""
    current = _lock(db, actor, asset_id)
    if current.voided_at is not None:
        return _out(current)
    if version is not None and current.version != version:
        raise stale()
    row = db.execute(VOID, {"id": current.id, "account": actor.account_id}).one()
    reverse(db, source_type=ASSET_SOURCE, source_id=_disposal_source(str(row.id)), account_id=actor.account_id)
    reverse(db, source_type=ASSET_SOURCE, source_id=str(row.id), account_id=actor.account_id)
    _rebook(db, str(row.outlet_id), row.depreciation_from, actor.account_id)
    return _out(row)


def void(db: Session, actor: Actor, asset_id: UUID, version: int) -> AssetOut:
    """Membatalkan aset yang salah catat beserta seluruh jurnalnya; penyusutan bulan-bulan sebelumnya disusun ulang tanpa aset ini."""
    result = _cancel(db, actor, asset_id, version)
    db.commit()
    return result
