"""Rute setoran modal dan prive; baca dengan izin lihat pembukuan, catat dengan izin catat jurnal."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.capital import service
from app.capital.schemas import MovementCreate, MovementOut, MovementPage
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size

router = APIRouter(prefix="/v1/capital-movements", tags=["capital-movements"])


@router.get("")
def list_movements(
    response: Response,
    outlet_id: UUID | None = None,
    include_voided: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires("ledger.view")),
    db: Session = Depends(get_db),
) -> MovementPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, outlet_id=outlet_id, include_voided=include_voided, size=page_size(size), page_token=page_token)


@router.post("", status_code=201)
def create_movement(body: MovementCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires("ledger.record")), db: Session = Depends(get_db)) -> MovementOut:
    response.headers["Cache-Control"] = "no-store"
    return service.create(db, actor, body, key)


@router.get("/{movement_id}")
def get_movement(movement_id: UUID, response: Response, actor: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)) -> MovementOut:
    response.headers["Cache-Control"] = "no-store"
    return service.get(db, actor, movement_id)


@router.post("/{movement_id}:void")
def void_movement(movement_id: UUID, response: Response, actor: Actor = Depends(requires("ledger.record")), db: Session = Depends(get_db)) -> MovementOut:
    response.headers["Cache-Control"] = "no-store"
    return service.void(db, actor, movement_id)
