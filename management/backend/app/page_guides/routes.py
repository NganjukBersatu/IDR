"""Rute panduan halaman; setiap anggota usaha boleh membaca dan menyuntingnya."""

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.versioning import expected_version
from app.page_guides import service
from app.page_guides.schemas import PAGE_KEY_MAX, PAGE_KEY_PATTERN, GuideCreate, GuideOut, GuideUpdate

router = APIRouter(prefix="/v1/page-guides", tags=["page-guides"])
MEMBER = "business.view"
PageKey = Path(pattern=PAGE_KEY_PATTERN, max_length=PAGE_KEY_MAX)


def _single(response: Response, guide: GuideOut) -> GuideOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = guide.etag
    return guide


@router.get("/{page_key}")
def get_guide(response: Response, page_key: str = PageKey, actor: Actor = Depends(requires(MEMBER)), db: Session = Depends(get_db)) -> GuideOut:
    return _single(response, service.get(db, actor, page_key))


@router.post("", status_code=201)
def create_guide(body: GuideCreate, response: Response, actor: Actor = Depends(requires(MEMBER)), db: Session = Depends(get_db)) -> GuideOut:
    return _single(response, service.create(db, actor, body))


@router.patch("/{page_key}")
def update_guide(
    body: GuideUpdate, response: Response, page_key: str = PageKey, version: int = Depends(expected_version), actor: Actor = Depends(requires(MEMBER)), db: Session = Depends(get_db)
) -> GuideOut:
    return _single(response, service.update(db, actor, page_key, version, body))


@router.delete("/{page_key}", status_code=204)
def delete_guide(page_key: str = PageKey, version: int = Depends(expected_version), actor: Actor = Depends(requires(MEMBER)), db: Session = Depends(get_db)) -> None:
    service.delete(db, actor, page_key, version)
