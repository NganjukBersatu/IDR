"""Rute tagihan, pembelian tempo, dan pembayarannya; semua jawaban memuat data usaha, jadi tidak disimpan cache."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.errors import FORBIDDEN, DomainError
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.payables import payments, service
from app.payables.schemas import FundAccountOut, PayableCreate, PayableOut, PayablePage, PayablePatch, PaymentCreate, PaymentList, PaymentOut, StatusFilter

router = APIRouter(prefix="/v1/payables", tags=["payables"])
RECORD = "payable.record"
PAY = "payable.pay"


def _reader(actor: Actor = Depends(requires("business.view"))) -> Actor:
    if not (actor.can(RECORD) or actor.can(PAY) or actor.can("ledger.view")):
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
    return actor


def _single(response: Response, payable: PayableOut) -> PayableOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = payable.etag
    return payable


@router.get("")
def list_payables(
    response: Response,
    status: StatusFilter = "open",
    outlet_id: UUID | None = None,
    supplier_id: UUID | None = None,
    kind: Literal["bill", "purchase"] | None = None,
    q: str | None = Query(None, max_length=100),
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(_reader),
    db: Session = Depends(get_db),
) -> PayablePage:
    """Urut dari jatuh tempo terdekat; yang tanpa jatuh tempo di akhir."""
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, status=status, outlet_id=outlet_id, supplier_id=supplier_id, kind=kind, search=q, size=page_size(size), page_token=page_token)


@router.get("/fund-accounts")
def list_fund_accounts(response: Response, _actor: Actor = Depends(requires(PAY)), db: Session = Depends(get_db)) -> list[FundAccountOut]:
    """Akun kas yang boleh dipilih sebagai sumber pembayaran."""
    response.headers["Cache-Control"] = "no-store"
    accounts = payments.fund_accounts(db)
    db.commit()
    return accounts


@router.get("/{payable_id}")
def get_payable(payable_id: UUID, response: Response, actor: Actor = Depends(_reader), db: Session = Depends(get_db)) -> PayableOut:
    return _single(response, service.get(db, actor, payable_id))


@router.post("", status_code=201)
def create_payable(body: PayableCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> PayableOut:
    return _single(response, service.create(db, actor, body, key))


@router.patch("/{payable_id}")
def update_payable(
    payable_id: UUID, body: PayablePatch, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)
) -> PayableOut:
    return _single(response, service.update(db, actor, payable_id, version, body))


@router.post("/{payable_id}:void")
def void_payable(payable_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> PayableOut:
    return _single(response, service.void(db, actor, payable_id, version))


@router.get("/{payable_id}/payments")
def list_payments(payable_id: UUID, response: Response, actor: Actor = Depends(_reader), db: Session = Depends(get_db)) -> PaymentList:
    response.headers["Cache-Control"] = "no-store"
    return payments.list_for(db, actor, payable_id)


@router.post("/{payable_id}/payments", status_code=201)
def create_payment(payable_id: UUID, body: PaymentCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(PAY)), db: Session = Depends(get_db)) -> PaymentOut:
    response.headers["Cache-Control"] = "no-store"
    return payments.create(db, actor, payable_id, body, key)


@router.post("/{payable_id}/payments/{payment_id}:void")
def void_payment(payable_id: UUID, payment_id: UUID, response: Response, actor: Actor = Depends(requires(PAY)), db: Session = Depends(get_db)) -> PaymentOut:
    response.headers["Cache-Control"] = "no-store"
    return payments.void(db, actor, payable_id, payment_id)
