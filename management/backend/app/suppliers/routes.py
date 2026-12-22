"""Rute pemasok; semua jawaban memuat data usaha, jadi tidak disimpan cache."""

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
from app.suppliers import service
from app.suppliers.schemas import SupplierCreate, SupplierOut, SupplierPage, SupplierPatch

router = APIRouter(prefix="/v1/suppliers", tags=["suppliers"])
# Memilih pemasok saat mencatat tagihan cukup dengan izin mencatat; mengubah daftar pemasok butuh izin kelola.
READERS = ("supplier.manage", "payable.record", "payable.pay")
MANAGE = "supplier.manage"


def _reader(actor: Actor = Depends(requires("business.view"))) -> Actor:
    if not any(actor.can(permission) for permission in READERS):
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
    return actor


def _single(response: Response, supplier: SupplierOut) -> SupplierOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = supplier.etag
    return supplier


@router.get("")
def list_suppliers(
    response: Response,
    outlet_id: UUID | None = None,
    archived: bool = False,
    q: str | None = Query(None, max_length=100),
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(_reader),
    db: Session = Depends(get_db),
) -> SupplierPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, outlet_id=outlet_id, archived=archived, search=q, size=page_size(size), page_token=page_token)


@router.get("/{supplier_id}")
def get_supplier(supplier_id: UUID, response: Response, actor: Actor = Depends(_reader), db: Session = Depends(get_db)) -> SupplierOut:
    return _single(response, service.get(db, actor, supplier_id))


@router.post("", status_code=201)
def create_supplier(body: SupplierCreate, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> SupplierOut:
    return _single(response, service.create(db, actor, body))


@router.patch("/{supplier_id}")
def update_supplier(
    supplier_id: UUID,
    body: SupplierPatch,
    response: Response,
    version: int = Depends(expected_version),
    actor: Actor = Depends(requires(MANAGE)),
    db: Session = Depends(get_db),
) -> SupplierOut:
    return _single(response, service.update(db, actor, supplier_id, version, body))


@router.post("/{supplier_id}:archive")
def archive_supplier(supplier_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> SupplierOut:
    return _single(response, service.set_archived(db, actor, supplier_id, version, archive=True))


@router.post("/{supplier_id}:restore")
def restore_supplier(supplier_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> SupplierOut:
    return _single(response, service.set_archived(db, actor, supplier_id, version, archive=False))


@router.delete("/{supplier_id}", status_code=204)
def delete_supplier(supplier_id: UUID, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    service.remove(db, actor, supplier_id, version)
    return Response(status_code=204)
