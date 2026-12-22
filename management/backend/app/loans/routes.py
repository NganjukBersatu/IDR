"""Rute pinjaman dan cicilan; baca dengan izin lihat pembukuan, catat dengan izin catat jurnal."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.loans import service
from app.loans.schemas import LoanCreate, LoanOut, LoanPage, LoanPaymentCreate, LoanPaymentList, LoanPaymentOut

VIEW = "ledger.view"
RECORD = "ledger.record"
router = APIRouter(prefix="/v1/loans", tags=["loans"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("")
def list_loans(
    response: Response,
    outlet_id: UUID | None = None,
    include_voided: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> LoanPage:
    _no_store(response)
    return service.list_page(db, actor, outlet_id=outlet_id, include_voided=include_voided, size=page_size(size), page_token=page_token)


@router.post("", status_code=201)
def create_loan(body: LoanCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> LoanOut:
    _no_store(response)
    return service.create(db, actor, body, key)


@router.get("/{loan_id}")
def get_loan(loan_id: UUID, response: Response, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> LoanOut:
    _no_store(response)
    return service.get(db, actor, loan_id)


@router.post("/{loan_id}:void")
def void_loan(loan_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> LoanOut:
    _no_store(response)
    return service.void(db, actor, loan_id)


@router.get("/{loan_id}/payments")
def list_payments(loan_id: UUID, response: Response, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> LoanPaymentList:
    _no_store(response)
    return service.payments(db, actor, loan_id)


@router.post("/{loan_id}/payments", status_code=201)
def create_payment(
    loan_id: UUID, body: LoanPaymentCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)
) -> LoanPaymentOut:
    _no_store(response)
    return service.pay(db, actor, loan_id, body, key)


@router.post("/{loan_id}/payments/{payment_id}:void")
def void_payment(loan_id: UUID, payment_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> LoanPaymentOut:
    _no_store(response)
    return service.void_payment(db, actor, loan_id, payment_id)
