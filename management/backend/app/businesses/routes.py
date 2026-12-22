"""Akun yang sedang masuk, daftar usahanya, dan berpindah usaha aktif."""

from datetime import date

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access import sessions
from app.core.access.actor import Actor
from app.core.access.guard import signed_in
from app.core.database import act_as, get_db
from app.core.errors import NOT_FOUND, DomainError

router = APIRouter(prefix="/v1", tags=["businesses"])

# Satu orang bisa memegang banyak usaha; batas ini menahan daftar tanpa halaman tetap kecil.
BUSINESS_LIMIT = 200
ACCOUNT = text("SELECT display_name FROM accounts WHERE id = :account")
MY_BUSINESSES = text(
    "SELECT b.id, b.name FROM business_members m JOIN businesses b ON b.id = m.business_id "
    "WHERE m.account_id = :account AND m.revoked_at IS NULL AND b.archived_at IS NULL ORDER BY b.name, b.id LIMIT :limit"
)
ADMIN_URL = text("SELECT pos_admin_url FROM store_links WHERE business_id = :business AND unlinked_at IS NULL AND pos_admin_url IS NOT NULL ORDER BY linked_at, id LIMIT 1")
# Merek usaha disimpan di usaha sendiri (diambil dari toko pertama yang bermerek), jadi tetap ada walau tautan tokonya dilepas.
STORE_BRAND = text("SELECT brand FROM businesses WHERE id = :business")
# Sesi tanpa usaha yang sedang memilih tujuan tautan memakai palet toko yang akan ditautkan, supaya halamannya sudah bermerek toko itu.
PENDING_BRAND = text("SELECT entry -> 'brand' FROM entry_choices WHERE account_id = mgmt_account() AND expires_at > now() AND entry ->> 'brand' IS NOT NULL ORDER BY expires_at DESC LIMIT 1")
BOOKS_START = text("SELECT books_start_on FROM businesses WHERE id = :business")
OUTLETS = text("SELECT id, name FROM business_outlets WHERE business_id = :business AND archived_at IS NULL ORDER BY name, id")


class BusinessOut(BaseModel):
    id: str
    name: str


class OutletOut(BaseModel):
    id: str
    name: str


class MeOut(BaseModel):
    account_id: str
    display_name: str
    businesses: list[BusinessOut]
    active_business_id: str | None
    permissions: list[str]
    outlets: list[OutletOut]
    # Akun tanpa batas cabang boleh membaca gabungan semua cabang.
    all_outlets: bool
    # Alamat web admin kasir usaha aktif, untuk menu kembali ke kasir; kosong bila belum pernah masuk lewat web admin.
    pos_admin_url: str | None
    # Nama dan palet toko tempat sesi masuk (bentuk yang diperiksa saat masuk); kosong memakai merek platform.
    store_brand: dict[str, object] | None
    # Hari pertama data POS usaha aktif; daftar bulan pembukuan dimulai dari bulan ini.
    books_start_on: date | None


class SwitchIn(BaseModel):
    business_id: str = Field(min_length=36, max_length=36)


@router.get("/me")
def me(response: Response, actor: Actor = Depends(signed_in), db: Session = Depends(get_db)) -> MeOut:
    response.headers["Cache-Control"] = "no-store"
    name = db.execute(ACCOUNT, {"account": actor.account_id}).scalar_one()
    businesses = [BusinessOut(id=str(row.id), name=row.name) for row in db.execute(MY_BUSINESSES, {"account": actor.account_id, "limit": BUSINESS_LIMIT})]
    outlets: list[OutletOut] = []
    admin_url: str | None = None
    store_brand: dict[str, object] | None = None
    books_start_on: date | None = None
    if actor.business_id is not None:
        books_start_on = db.execute(BOOKS_START, {"business": actor.business_id}).scalar()
        admin_url = db.execute(ADMIN_URL, {"business": actor.business_id}).scalar()
        store_brand = db.execute(STORE_BRAND, {"business": actor.business_id}).scalar()
        outlets = [OutletOut(id=str(row.id), name=row.name) for row in db.execute(OUTLETS, {"business": actor.business_id}) if actor.reaches_outlet(str(row.id))]
    else:
        store_brand = db.execute(PENDING_BRAND).scalar()
    return MeOut(
        account_id=str(actor.account_id),
        display_name=name,
        businesses=businesses,
        active_business_id=actor.business_id,
        permissions=sorted(actor.permissions),
        outlets=outlets,
        all_outlets=not actor.outlet_ids,
        pos_admin_url=admin_url,
        store_brand=store_brand,
        books_start_on=books_start_on,
    )


@router.put("/session/business", status_code=204)
def switch(body: SwitchIn, actor: Actor = Depends(signed_in), db: Session = Depends(get_db)) -> Response:
    """Pindah usaha aktif; usaha yang bukan milik akun ini dijawab sama seperti tidak ada."""
    owned = {str(row.id) for row in db.execute(MY_BUSINESSES, {"account": actor.account_id, "limit": BUSINESS_LIMIT})}
    if body.business_id not in owned:
        raise DomainError(messages.BUSINESS_UNKNOWN, NOT_FOUND, "BUSINESS_UNKNOWN")
    act_as(db, account_id=actor.account_id, business_id=None)
    sessions.switch_business(db, actor.session_id, body.business_id)
    db.commit()
    return Response(status_code=204)
