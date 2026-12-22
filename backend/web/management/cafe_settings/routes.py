"""HTTP surface of the cafe settings; every rule lives in the service."""
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from app.core import cache, uploads
from app.core.auth import require_permission, writable_outlet_id
from app.core.database import get_db
from app.core.errors import DomainError
from app.models.user import User
from web.management.cafe_settings import receipt_logo, service
from web.management.cafe_settings.constants import PERMISSION_MANAGE
from web.management.cafe_settings.mappers import settings_out
from web.management.cafe_settings.schemas import CafeSettingsIn, CafeSettingsOut
from web.management.cafe_settings.upload import RULE

router = APIRouter(prefix="/cafe-settings", tags=["v2-cafe-settings"])

SETTINGS = TypeAdapter(CafeSettingsOut)
PNG = "image/png"
# Logo berganti tanpa mengganti alamatnya, jadi peramban selalu bertanya ulang.
NO_STORE = {"Cache-Control": "no-store"}


@contextmanager
def _domain_errors() -> Iterator[None]:
    """A business rule that rejects the request becomes the HTTP answer the screen reads."""
    try:
        yield
    except DomainError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from error


@router.get("", response_model=CafeSettingsOut)
def read_settings(
    outlet_id: str = Depends(writable_outlet_id),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    def build() -> CafeSettingsOut:
        with _domain_errors():
            return settings_out(outlet_id, service.read(db, outlet_id))

    return cache.read("web.cafe-settings", (outlet_id,), build, SETTINGS, cache.REFERENCE_SECONDS)


@router.put("", response_model=CafeSettingsOut)
def update_settings(
    body: CafeSettingsIn,
    outlet_id: str = Depends(writable_outlet_id),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    with _domain_errors():
        return settings_out(outlet_id, service.update(db, outlet_id, body.model_dump(exclude_unset=True)))


@router.get("/receipt-logo", response_class=Response, responses={200: {"content": {PNG: {}}}})
def read_receipt_logo(
    outlet_id: str = Depends(writable_outlet_id),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    with _domain_errors():
        return Response(receipt_logo.current(db, outlet_id), media_type=PNG, headers=NO_STORE)


@router.post("/receipt-logo/preview", response_class=Response, responses={200: {"content": {PNG: {}}}})
async def preview_receipt_logo(
    file: UploadFile = File(...),
    _outlet_id: str = Depends(writable_outlet_id),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    with _domain_errors():
        image = await uploads.receive(file, RULE)
        return Response(receipt_logo.preview(image), media_type=PNG, headers=NO_STORE)


@router.put("/receipt-logo", response_model=CafeSettingsOut)
async def save_receipt_logo(
    file: UploadFile = File(...),
    outlet_id: str = Depends(writable_outlet_id),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    with _domain_errors():
        image = await uploads.receive(file, RULE)
        return settings_out(outlet_id, receipt_logo.save(db, outlet_id, image))


@router.delete("/receipt-logo", response_model=CafeSettingsOut)
def remove_receipt_logo(
    outlet_id: str = Depends(writable_outlet_id),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission(PERMISSION_MANAGE)),
):
    with _domain_errors():
        return settings_out(outlet_id, receipt_logo.remove(db, outlet_id))
