"""Saldo awal yang tidak ada di kasir: satu formulir per usaha, satu jurnal yang lawannya Modal Disetor per cabang.

Tanggalnya sehari sebelum hari pertama data kasir (businesses.books_start_on) supaya tidak tumpang tindih dengan jurnal harian;
usaha tanpa kasir memilih tanggalnya sendiri. Persediaan, kas laci, dan bon sejak hari pertama kasir sudah mengalir lewat
jurnal harian, jadi tidak diusulkan di sini.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, FORBIDDEN, DomainError
from app.core.money import ZERO, Money
from app.core.versioning import etag, stale
from app.ledger.chart import CASH_KEYS
from app.ledger.posting import PostingLine, PostingRequest, post, reverse

SOURCE_TYPE = "opening_balance"
COUNTER_KEY = "owner_capital"
CASH_ORIGIN = "cash_account"
# Akun kontra aset yang saldo normalnya di kredit.
CREDIT_NORMAL_ASSET_KEYS = frozenset({"accumulated_depreciation"})
MAX_LINES = 400
BOOKS_START = text("SELECT books_start_on FROM businesses WHERE id = mgmt_business()")
SET = text("SELECT id, opening_on, version, updated_by_account_id FROM opening_balance_sets WHERE business_id = mgmt_business() FOR UPDATE")
LINES = text(
    "SELECT l.outlet_id, l.account_id, l.amount, a.kind, a.system_key, a.origin_type FROM opening_balance_lines l "
    "JOIN ledger_accounts a ON a.business_id = l.business_id AND a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND l.set_id = :set ORDER BY l.outlet_id, a.code, l.account_id"
)
ACCOUNTS = text("SELECT id, kind, system_key, archived_at FROM ledger_accounts WHERE business_id = mgmt_business() AND id = ANY(CAST(:ids AS uuid[]))")
OUTLETS = text("SELECT id FROM business_outlets WHERE business_id = mgmt_business() AND id = ANY(CAST(:ids AS uuid[])) AND archived_at IS NULL")
INSERT_SET = text("INSERT INTO opening_balance_sets (business_id, updated_by_account_id, opening_on) VALUES (mgmt_business(), :account, :opening_on) RETURNING id, version")
UPDATE_SET = text(
    "UPDATE opening_balance_sets SET opening_on = :opening_on, updated_by_account_id = :account, updated_at = now(), version = version + 1 "
    "WHERE business_id = mgmt_business() AND id = :id RETURNING id, version"
)
DELETE_LINES = text("DELETE FROM opening_balance_lines WHERE business_id = mgmt_business() AND set_id = :set")
INSERT_LINE = text("INSERT INTO opening_balance_lines (business_id, set_id, outlet_id, account_id, amount) VALUES (mgmt_business(), :set, :outlet, :account, :amount)")


class BalanceLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    account_id: UUID
    # Saldo di sisi normal akunnya: aset di debit (akumulasi penyusutan di kredit), liabilitas dan ekuitas di kredit.
    amount: Money

    @field_validator("amount")
    @classmethod
    def _positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount")
        return value


class OpeningBalancesWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Hanya untuk usaha tanpa data kasir; bila ada, tanggalnya mengikuti hari pertama data kasir.
    opening_on: date | None = None
    lines: list[BalanceLine] = Field(max_length=MAX_LINES)


class OpeningBalancesOut(BaseModel):
    opening_on: date | None
    # True bila tanggal mengikuti hari pertama data kasir dan tidak bisa dipilih.
    date_follows_cashier: bool
    lines: list[BalanceLine]
    # Kosong bila saldo awal belum pernah disimpan; simpan pertama tanpa If-Match.
    etag: str


@dataclass(frozen=True)
class _Line:
    outlet_id: str
    account_id: str
    amount: Decimal
    kind: str
    system_key: str | None
    origin_type: str | None


def _cashier_date(db: Session) -> date | None:
    books_start = db.execute(BOOKS_START).scalar()
    return None if books_start is None else books_start - timedelta(days=1)


def _lines(db: Session, set_id: object) -> list[_Line]:
    return [_Line(str(row.outlet_id), str(row.account_id), row.amount, row.kind, row.system_key, row.origin_type) for row in db.execute(LINES, {"set": set_id})]


def _out(db: Session, current: Row[tuple[object, ...]] | None) -> OpeningBalancesOut:
    cashier_date = _cashier_date(db)
    if current is None:
        return OpeningBalancesOut(opening_on=cashier_date, date_follows_cashier=cashier_date is not None, lines=[], etag="")
    lines = [BalanceLine(outlet_id=UUID(line.outlet_id), account_id=UUID(line.account_id), amount=line.amount) for line in _lines(db, current.id)]
    return OpeningBalancesOut(opening_on=current.opening_on, date_follows_cashier=cashier_date is not None, lines=lines, etag=etag(current.version))


def get(db: Session) -> OpeningBalancesOut:
    return _out(db, db.execute(SET).first())


def _debit_normal(line: _Line) -> bool:
    return line.kind == "asset" and line.system_key not in CREDIT_NORMAL_ASSET_KEYS


def _is_cash(line: _Line) -> bool:
    return line.system_key in CASH_KEYS or line.origin_type == CASH_ORIGIN


def _post(db: Session, *, set_id: str, version: int, opening_on: date, account_id: str) -> None:
    """Satu jurnal untuk seluruh saldo awal; selisih debit dan kredit tiap cabang dicatat ke Modal Disetor cabang itu.

    Baris kas dan baris bukan kas tiap cabang dinomori sebagai pasangan sendiri dengan Modal Disetor, supaya arus kas hanya membaca kasnya.
    """
    lines = _lines(db, set_id)
    if not lines:
        reverse(db, source_type=SOURCE_TYPE, source_id=set_id, account_id=account_id)
        return
    groups: dict[tuple[str, bool], list[_Line]] = {}
    for line in lines:
        groups.setdefault((line.outlet_id, not _is_cash(line)), []).append(line)
    posting: list[PostingLine] = []
    for pair, ((outlet_id, _), members) in enumerate(sorted(groups.items()), start=1):
        difference = ZERO
        for line in members:
            debit = _debit_normal(line)
            posting.append(PostingLine(debit=line.amount if debit else ZERO, credit=ZERO if debit else line.amount, account_id=line.account_id, outlet_id=outlet_id, pair=pair))
            difference += line.amount if debit else -line.amount
        if difference != ZERO:
            counter = PostingLine(debit=ZERO if difference > ZERO else -difference, credit=difference if difference > ZERO else ZERO, system_key=COUNTER_KEY, outlet_id=outlet_id, pair=pair)
            posting.append(counter)
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=set_id,
        revision=version,
        entry_date=opening_on,
        lines=tuple(posting),
        memo="Saldo awal",
        created_by_account_id=account_id,
    )
    post(db, request)


def _check(db: Session, body: OpeningBalancesWrite) -> None:
    pairs = [(line.outlet_id, line.account_id) for line in body.lines]
    if len(set(pairs)) != len(pairs):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OPENING_BALANCE_DUPLICATE", "lines")
    outlets = {line.outlet_id for line in body.lines}
    found_outlets = {row.id for row in db.execute(OUTLETS, {"ids": [str(outlet) for outlet in outlets]})}
    if outlets - found_outlets:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "lines")
    accounts = {line.account_id for line in body.lines}
    rows = db.execute(ACCOUNTS, {"ids": [str(account) for account in accounts]}).all()
    usable = {row.id for row in rows if row.archived_at is None and row.kind in ("asset", "liability", "equity") and row.system_key != COUNTER_KEY}
    if accounts - usable:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OPENING_BALANCE_ACCOUNT_INVALID", "lines")


def save(db: Session, actor: Actor, body: OpeningBalancesWrite, version: int | None) -> OpeningBalancesOut:
    """Mengganti seluruh isi saldo awal; jurnal revisi lama dibalik dan revisi baru ditulis."""
    if actor.outlet_ids:
        # Saldo awal mencakup semua cabang, jadi hanya akun tanpa batas cabang yang boleh mengubahnya.
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
    current = db.execute(SET).first()
    if (current is None) != (version is None) or (current is not None and current.version != version):
        raise stale()
    cashier_date = _cashier_date(db)
    if cashier_date is not None and body.opening_on is not None and body.opening_on != cashier_date:
        raise DomainError(messages.OPENING_DATE_FOLLOWS_CASHIER, BAD_REQUEST, "OPENING_DATE_FOLLOWS_CASHIER", "opening_on")
    opening_on = cashier_date or body.opening_on
    if opening_on is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "opening_on")
    _check(db, body)
    values = {"account": actor.account_id, "opening_on": opening_on}
    saved = db.execute(INSERT_SET, values).one() if current is None else db.execute(UPDATE_SET, {**values, "id": current.id}).one()
    db.execute(DELETE_LINES, {"set": saved.id})
    if body.lines:
        db.execute(INSERT_LINE, [{"set": saved.id, "outlet": line.outlet_id, "account": line.account_id, "amount": line.amount} for line in body.lines])
    _post(db, set_id=str(saved.id), version=saved.version, opening_on=opening_on, account_id=actor.account_id)
    db.commit()
    return get(db)


def follow_cashier_start(db: Session) -> None:
    """Dipanggil penarik POS setelah books_start_on mundur: jurnal saldo awal dipindah ke tanggal barunya. Pemanggil yang commit."""
    current = db.execute(SET).first()
    cashier_date = _cashier_date(db)
    if current is None or cashier_date is None or current.opening_on == cashier_date:
        return
    saved = db.execute(UPDATE_SET, {"id": current.id, "opening_on": cashier_date, "account": current.updated_by_account_id}).one()
    _post(db, set_id=str(saved.id), version=saved.version, opening_on=cashier_date, account_id=str(current.updated_by_account_id))
