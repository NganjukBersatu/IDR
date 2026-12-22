"""Rute pengeluaran kasir dan pilihan kategorinya; semua jawaban memuat data usaha, jadi tidak disimpan cache."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.expense_categories import classification
from app.expense_categories.classification_schemas import ClassificationOut, ClassificationWrite, ExpensePage

router = APIRouter(prefix="/v1/expenses", tags=["expenses"])
MANAGE = "expense_category.manage"


def _single(response: Response, result: ClassificationOut) -> ClassificationOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = result.etag
    return result


@router.get("")
def list_expenses(
    response: Response,
    from_day: date,
    until_day: date,
    outlet_id: UUID | None = None,
    uncategorized: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(MANAGE)),
    db: Session = Depends(get_db),
) -> ExpensePage:
    """Rentang hari usaha dari `from_day` sampai sebelum `until_day`, paling panjang 92 hari."""
    response.headers["Cache-Control"] = "no-store"
    return classification.list_page(db, actor, outlet_id=outlet_id, from_day=from_day, until_day=until_day, uncategorized=uncategorized, size=page_size(size), page_token=page_token)


@router.post("/{expense_id}/classification", status_code=201)
def create_classification(expense_id: UUID, body: ClassificationWrite, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> ClassificationOut:
    return _single(response, classification.create(db, actor, expense_id, body))


@router.patch("/{expense_id}/classification")
def update_classification(
    expense_id: UUID, body: ClassificationWrite, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)
) -> ClassificationOut:
    return _single(response, classification.update(db, actor, expense_id, version, body))


@router.delete("/{expense_id}/classification", status_code=204)
def delete_classification(expense_id: UUID, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    classification.remove(db, actor, expense_id, version)
    return Response(status_code=204)
