"""Rute aset tetap; baca dengan izin lihat pembukuan, catat dengan izin catat jurnal."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.fixed_assets import service
from app.fixed_assets.schemas import AssetCreate, AssetDispose, AssetOut, AssetPage

VIEW = "ledger.view"
RECORD = "ledger.record"
router = APIRouter(prefix="/v1/fixed-assets", tags=["fixed-assets"])


def _answer(response: Response, result: AssetOut) -> AssetOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = result.etag
    return result


@router.get("")
def list_assets(
    response: Response,
    outlet_id: UUID | None = None,
    include_voided: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> AssetPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list_page(db, actor, outlet_id=outlet_id, include_voided=include_voided, size=page_size(size), page_token=page_token)


@router.post("", status_code=201)
def create_asset(body: AssetCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> AssetOut:
    return _answer(response, service.create(db, actor, body, key))


@router.get("/{asset_id}")
def get_asset(asset_id: UUID, response: Response, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> AssetOut:
    return _answer(response, service.get(db, actor, asset_id))


@router.post("/{asset_id}:dispose")
def dispose_asset(
    asset_id: UUID,
    body: AssetDispose,
    response: Response,
    version: int = Depends(expected_version),
    actor: Actor = Depends(requires(RECORD)),
    db: Session = Depends(get_db),
) -> AssetOut:
    return _answer(response, service.dispose(db, actor, asset_id, body, version))


@router.post("/{asset_id}:void")
def void_asset(asset_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(RECORD)), db: Session = Depends(get_db)) -> AssetOut:
    return _answer(response, service.void(db, actor, asset_id, version))
