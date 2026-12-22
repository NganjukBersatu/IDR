"""Rute penerimaan lain; jawaban berisi data keuangan usaha, jadi tidak disimpan cache."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.other_receipts import service
from app.other_receipts.schemas import FormChoices, ReceiptCreate, ReceiptOut, ReceiptPage, Suggestion

RECORD = "other_receipt.record"
router = APIRouter(prefix="/v1/other-receipts", tags=["other-receipts"])


@router.get("")
def list_receipts(
    response: Response,
    outlet_id: UUID | None = None,
    include_voided: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(RECORD)),
    db: Session = Depends(get_db),
) -> ReceiptPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, outlet_id=outlet_id, include_voided=include_voided, size=page_size(size), page_token=page_token)


@router.get("/choices")
def form_choices(response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> FormChoices:
    response.headers["Cache-Control"] = "no-store"
    return service.choices(db, actor)


@router.get("/suggestion")
def income_suggestion(response: Response, description: str = Query(min_length=1, max_length=400), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> Suggestion:
    """Akun pendapatan yang diusulkan dari keterangan yang sama sebelumnya."""
    response.headers["Cache-Control"] = "no-store"
    return service.suggestion(db, actor, description)


@router.post("", status_code=201)
def create_receipt(body: ReceiptCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ReceiptOut:
    response.headers["Cache-Control"] = "no-store"
    return service.create(db, actor, body, key)


@router.get("/{receipt_id}")
def get_receipt(receipt_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ReceiptOut:
    response.headers["Cache-Control"] = "no-store"
    return service.get(db, actor, receipt_id)


@router.post("/{receipt_id}:void")
def void_receipt(receipt_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ReceiptOut:
    response.headers["Cache-Control"] = "no-store"
    return service.void(db, actor, receipt_id)
