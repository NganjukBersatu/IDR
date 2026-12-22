"""Jalur internal untuk layanan Management: dilindungi kunci layanan, bukan sesi pengguna, dan tidak dikenali dari host toko."""
import hmac
import re
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.attempts import refusal
from app.auth.schemas import BrowserLoginIn
from app.auth.service import refuse_unknown
from app.core import stores
from app.core.database import get_db
from app.core.errors import CodedHTTPException, DomainError
from app.core.settings import settings
from app.management_link import changes, entry, exports
from app.store_brand.reader import BrandOut, brand_of

PREFIX = "/internal/management"
router = APIRouter(prefix=PREFIX, include_in_schema=False)

NOT_FOUND = 404
REFUSED = "Not found"
BAD_REQUEST = 400
FORBIDDEN = 403
RANGE_INVALID = "from and until are required for this stream, until after from, at most 31 days"
NOT_LINKED = "Store is not activated for Management"
STORE_ID = r"^[0-9a-f-]{36}$"


def service_caller(x_management_service_key: str = Header("", max_length=200)) -> None:
    """Tanpa kunci yang cocok, jalur ini dijawab seolah tidak ada; deploy tanpa Management mematikannya sama sekali."""
    key = settings.management_service_key
    if not key or not hmac.compare_digest(x_management_service_key, key):
        raise CodedHTTPException(NOT_FOUND, REFUSED, code="NOT_FOUND")


class NamedOut(BaseModel):
    id: str
    name: str


class UserOut(NamedOut):
    can_link: bool


class EntryOut(BaseModel):
    store: NamedOut
    user: UserOut
    outlets: list[NamedOut]
    remembered: bool
    brand: BrandOut | None
    admin_url: str | None


class SignInIn(BrowserLoginIn):
    # Alamat Management yang dibuka pengguna, dikirim layanan Management; dari sinilah tokonya dikenali.
    origin: str = Field(max_length=300, pattern=r"^https?://[a-z0-9.-]+(:\d+)?$")
    # Kode toko, hanya dibutuhkan bila satu alamat Management dipakai beberapa toko.
    store: str | None = Field(None, min_length=1, max_length=64)
    # Alamat web admin asal pengguna, dibawa tautan menu Management; dipakai hanya bila host-nya milik toko yang sama.
    admin_url: str | None = Field(None, max_length=300, pattern=r"^https?://[a-z0-9.-]+(:\d+)?$")


@router.post("/sign-ins", dependencies=[Depends(service_caller)])
def sign_in(body: SignInIn, db: Session = Depends(get_db)) -> EntryOut:
    """Nama pengguna dan kata sandi akun toko diperiksa untuk Management; tidak ada sesi POS yang dibuat."""
    try:
        store_id = entry.store_at(db, body.origin, body.store.strip().lower() if body.store else None)
        if store_id is None:
            raise refuse_unknown(body.password)
        admin_url = entry.admin_url(db, body.admin_url, store_id)
        with stores.using(store_id):
            entered = entry.sign_in(db, store_id, body.username, body.password, body.remember)
            brand = brand_of(db, store_id)
    except DomainError as error:
        raise refusal(error) from error
    return EntryOut(
        store=NamedOut(id=entered.store_id, name=entered.store_name),
        user=UserOut(id=entered.user_id, name=entered.user_name, can_link=entered.can_link),
        outlets=[NamedOut(id=outlet_id, name=name) for outlet_id, name in entered.outlets],
        remembered=entered.remembered,
        brand=brand,
        admin_url=admin_url,
    )


class ChangeOut(BaseModel):
    id: str
    source: str
    business_day: date | None


class ChangesOut(BaseModel):
    changes: list[ChangeOut]


class AcknowledgeIn(BaseModel):
    ids: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(min_length=1, max_length=changes.PAGE_LIMIT)


def _linked_store(db: Session, store_id: str) -> None:
    if not re.fullmatch(STORE_ID, store_id):
        raise CodedHTTPException(NOT_FOUND, REFUSED, code="NOT_FOUND")
    if not entry.is_linked(db):
        raise CodedHTTPException(FORBIDDEN, NOT_LINKED, code="STORE_NOT_LINKED")


# Didaftarkan sebelum jalur aliran umum di bawah, yang juga cocok dengan /stores/{store_id}/changes.
@router.get("/stores/{store_id}/changes", dependencies=[Depends(service_caller)])
def pending_changes(store_id: str, db: Session = Depends(get_db)) -> ChangesOut:
    """Hari usaha toko yang berubah sejak catatan terakhir yang dihapus Management, tertua dulu."""
    with stores.using(store_id):
        _linked_store(db, store_id)
        found = changes.pending(db)
    return ChangesOut(changes=[ChangeOut(id=change.id, source=change.source, business_day=change.business_day) for change in found])


@router.post("/stores/{store_id}/changes:acknowledge", status_code=204, dependencies=[Depends(service_caller)])
def acknowledge_changes(store_id: str, body: AcknowledgeIn, db: Session = Depends(get_db)) -> None:
    """Catatan yang sudah diolah Management dihapus per ID, sehingga catatan yang datang sesudah dibaca tetap tinggal."""
    with stores.using(store_id):
        _linked_store(db, store_id)
        changes.acknowledge(db, body.ids)


class AbsenceTimesOut(BaseModel):
    checked_at: datetime
    due_days: list[date]
    next_at: datetime | None


@router.get("/stores/{store_id}/absence-times", dependencies=[Depends(service_caller)])
def absence_times(store_id: str, after: AwareDatetime, db: Session = Depends(get_db)) -> AbsenceTimesOut:
    """Hari yang alpa otomatisnya mulai berlaku sejak `after`, dan kapan alpa berikutnya berlaku."""
    with stores.using(store_id):
        _linked_store(db, store_id)
        found = exports.absence_times(db, after)
    return AbsenceTimesOut(checked_at=found.checked_at, due_days=found.due_days, next_at=found.next_at)


class ExportOut(BaseModel):
    rows: list[dict[str, object]]
    next_after: str | None = None


@router.get("/stores/{store_id}/{stream}", dependencies=[Depends(service_caller)])
def export(
    store_id: str,
    stream: str,
    db: Session = Depends(get_db),
    start: date | None = Query(None, alias="from"),
    until: date | None = None,
    after: str | None = Query(None, max_length=64),
) -> ExportOut:
    """Satu aliran data toko yang sudah diaktifkan; aliran berentang wajib membawa from dan until (paling lama 31 hari)."""
    if stream not in exports.STREAMS or not re.fullmatch(STORE_ID, store_id):
        raise CodedHTTPException(NOT_FOUND, REFUSED, code="NOT_FOUND")
    ranged = stream in exports.RANGED
    if ranged and (start is None or until is None or until <= start or (until - start).days > exports.MAX_RANGE_DAYS):
        raise CodedHTTPException(BAD_REQUEST, RANGE_INVALID, code="RANGE_INVALID")
    with stores.using(store_id):
        if not entry.is_linked(db):
            raise CodedHTTPException(FORBIDDEN, NOT_LINKED, code="STORE_NOT_LINKED")
        return _read(db, stream, start, until, after)


def _read(db: Session, stream: str, start: date | None, until: date | None, after: str | None) -> ExportOut:
    if stream == "daily":
        assert start is not None and until is not None  # dijamin pemeriksaan rentang di atas
        return ExportOut(rows=exports.daily(db, start, exports.range_end(until)))
    if stream == "category_daily":
        assert start is not None and until is not None  # dijamin pemeriksaan rentang di atas
        return ExportOut(rows=exports.category_daily(db, start, exports.range_end(until)))
    if stream in exports.RANGED:
        assert start is not None and until is not None  # dijamin pemeriksaan rentang di atas
        ranged_reader = {
            "expenses": exports.expenses,
            "attendance": exports.attendance,
            "overtime": exports.overtime,
            "leaves": exports.leaves,
            "day_offs": exports.day_offs,
            "ingredient_cards": exports.ingredient_cards,
        }[stream]
        page = ranged_reader(db, start, exports.range_end(until), after)
    else:
        if stream == "bounds":
            page = exports.bounds(db)
            return ExportOut(rows=page.rows)
        plain_reader = {"outlets": exports.outlets, "users": exports.users, "payment_methods": exports.payment_methods}[stream]
        page = plain_reader(db, after)
    return ExportOut(rows=page.rows, next_after=page.next_after)


class GroupStoresOut(BaseModel):
    stores: list[NamedOut]


@router.get("/group-stores", dependencies=[Depends(service_caller)])
def group_stores(via: list[str] = Query(..., min_length=1, max_length=100), db: Session = Depends(get_db)) -> GroupStoresOut:
    """Toko yang boleh ditautkan usaha yang sudah memiliki toko `via`."""
    return GroupStoresOut(stores=[NamedOut(id=store_id, name=name) for store_id, name in entry.group_stores(db, via)])


class LinkIn(BaseModel):
    via: list[str] = Field(min_length=1, max_length=100)


class LinkedOut(BaseModel):
    store: NamedOut
    outlets: list[NamedOut]
    brand: BrandOut | None


@router.put("/stores/{store_id}/link", dependencies=[Depends(service_caller)])
def link(store_id: str, body: LinkIn, db: Session = Depends(get_db)) -> LinkedOut:
    """Menautkan toko segrup tanpa akun toko; toko di luar grup dijawab seolah tidak ada."""
    if store_id not in {found for found, _ in entry.group_stores(db, body.via)}:
        raise CodedHTTPException(NOT_FOUND, REFUSED, code="NOT_FOUND")
    with stores.using(store_id):
        linked = entry.link(db, store_id)
        brand = brand_of(db, store_id)
    return LinkedOut(store=NamedOut(id=store_id, name=linked.store_name), outlets=[NamedOut(id=outlet_id, name=name) for outlet_id, name in linked.outlets], brand=brand)


@router.delete("/stores/{store_id}/link", status_code=204, dependencies=[Depends(service_caller)])
def unlink(store_id: str, db: Session = Depends(get_db)) -> None:
    """Toko dilepas di Management: datanya tidak dibuka lagi untuk penarik sampai pengguna berizin mengaktifkannya kembali."""
    if not re.fullmatch(STORE_ID, store_id):
        raise CodedHTTPException(NOT_FOUND, REFUSED, code="NOT_FOUND")
    with stores.using(store_id):
        entry.unlink(db)
