"""Rute pengeluaran operasional; jawaban berisi data keuangan usaha, jadi tidak disimpan cache."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.operating_expenses import service
from app.operating_expenses.schemas import ExpenseCreate, ExpenseOut, ExpensePage, FormChoices

RECORD = "operating_expense.record"
router = APIRouter(prefix="/v1/operating-expenses", tags=["operating-expenses"])


@router.get("")
def list_expenses(
    response: Response,
    outlet_id: UUID | None = None,
    include_voided: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(RECORD)),
    db: Session = Depends(get_db),
) -> ExpensePage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, outlet_id=outlet_id, include_voided=include_voided, size=page_size(size), page_token=page_token)


@router.get("/choices")
def form_choices(response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> FormChoices:
    response.headers["Cache-Control"] = "no-store"
    return service.choices(db, actor)


@router.post("", status_code=201)
def create_expense(body: ExpenseCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ExpenseOut:
    response.headers["Cache-Control"] = "no-store"
    return service.create(db, actor, body, key)


@router.get("/{expense_id}")
def get_expense(expense_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ExpenseOut:
    response.headers["Cache-Control"] = "no-store"
    return service.get(db, actor, expense_id)


@router.post("/{expense_id}:void")
def void_expense(expense_id: UUID, response: Response, actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> ExpenseOut:
    response.headers["Cache-Control"] = "no-store"
    return service.void(db, actor, expense_id)
