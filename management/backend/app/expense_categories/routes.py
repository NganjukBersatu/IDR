"""Rute kategori pengeluaran; semua jawaban memuat data usaha, jadi tidak disimpan cache."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.errors import FORBIDDEN, DomainError
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.expense_categories import service
from app.expense_categories.schemas import CategoryOut, CategoryPage, CategoryWrite

router = APIRouter(prefix="/v1/expense-categories", tags=["expense-categories"])
MANAGE = "expense_category.manage"
# Laporan beban perlu nama kategori, jadi pembaca pembukuan juga boleh melihat daftarnya.
READERS = (MANAGE, "ledger.view")


def _reader(actor: Actor = Depends(requires("business.view"))) -> Actor:
    if not any(actor.can(permission) for permission in READERS):
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
    return actor


def _single(response: Response, category: CategoryOut) -> CategoryOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = category.etag
    return category


@router.get("")
def list_categories(
    response: Response,
    archived: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(_reader),
    db: Session = Depends(get_db),
) -> CategoryPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, archived=archived, size=page_size(size), page_token=page_token)


@router.get("/{category_id}")
def get_category(category_id: UUID, response: Response, actor: Actor = Depends(_reader), db: Session = Depends(get_db)) -> CategoryOut:
    return _single(response, service.get(db, actor, category_id))


@router.post("", status_code=201)
def create_category(body: CategoryWrite, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> CategoryOut:
    return _single(response, service.create(db, actor, body))


@router.patch("/{category_id}")
def rename_category(
    category_id: UUID, body: CategoryWrite, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)
) -> CategoryOut:
    return _single(response, service.rename(db, actor, category_id, version, body))


@router.post("/{category_id}:archive")
def archive_category(category_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> CategoryOut:
    return _single(response, service.set_archived(db, actor, category_id, version, archive=True))


@router.post("/{category_id}:restore")
def restore_category(category_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> CategoryOut:
    return _single(response, service.set_archived(db, actor, category_id, version, archive=False))


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: UUID, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    service.remove(db, actor, category_id, version)
    return Response(status_code=204)
