"""Merek toko sebelum masuk: web admin dan PWA membacanya per host untuk warna, nama, logo, ikon, dan manifest."""
import hashlib

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core import messages, stores
from app.core.database import get_db
from app.core.errors import CodedHTTPException
from app.store_brand.reader import BrandOut, brand_of

NOT_MODIFIED = 304
NOT_FOUND = 404
# Merek publik dan jarang berubah: boleh disimpan sebentar, dan tetap dipakai saat backend terganggu (aturan 20.6.2).
CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300, stale-if-error=86400"
# Toko ditentukan dari host, jadi cache bersama wajib membedakan jawabannya per host.
VARY = "Host, X-Store-Host"

router = APIRouter(tags=["v2-store-brand"])


@router.get("/brand", response_model=BrandOut, responses={NOT_MODIFIED: {"description": "Merek tidak berubah sejak ETag ini."}})
def store_brand(request: Request, db: Session = Depends(get_db)) -> Response:
    store_id = stores.current()
    brand = brand_of(db, store_id) if store_id else None
    if brand is None:
        raise CodedHTTPException(NOT_FOUND, messages.STORE_UNKNOWN, "STORE_UNKNOWN")
    body = brand.model_dump_json()
    etag = f'"{hashlib.sha256(body.encode()).hexdigest()}"'
    headers = {"Cache-Control": CACHE_CONTROL, "ETag": etag, "Vary": VARY}
    sent = [tag.strip().removeprefix("W/") for tag in request.headers.get("if-none-match", "").split(",")]
    if etag in sent:
        return Response(status_code=NOT_MODIFIED, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)
