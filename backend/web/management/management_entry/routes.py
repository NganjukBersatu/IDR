"""Jalan pintas ke Management di web admin: alamat halaman masuknya, membawa alamat web admin ini untuk menu kembali di Management."""
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.database import get_db
from app.core.store_context import host_of
from app.management_link import entry
from app.models.user import User

router = APIRouter(prefix="/management-entry", tags=["web-management-entry"])

ENTRY_PATH = "/masuk"
ADMIN_PARAMETER = "admin"


class EntryOut(BaseModel):
    # Kosong bila akun ini tidak diizinkan masuk Management atau toko ini belum memakainya; tombolnya lalu tidak ditampilkan.
    entry_url: str | None


@router.get("", response_model=EntryOut)
def entry_address(request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)) -> EntryOut:
    response.headers["Cache-Control"] = "no-store"
    address = entry.web_url(db) if user.allows(entry.PERMISSION_ENTER) else None
    if not address:
        return EntryOut(entry_url=None)
    # Skema web admin sama dengan skema Management: keduanya di balik TLS yang sama, atau sama-sama lokal.
    admin_url = f"{urlsplit(address).scheme}://{host_of(dict(request.scope['headers']))}"
    return EntryOut(entry_url=f"{address}{ENTRY_PATH}?{urlencode({ADMIN_PARAMETER: admin_url})}")
