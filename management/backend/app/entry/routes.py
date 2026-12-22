"""Rute masuk dan keluar.

Halaman /masuk mengirim nama pengguna dan kata sandi akun toko ke rute ini dari situsnya sendiri (kiriman lintas situs ditolak);
pemeriksaannya dilakukan backend POS, dan toko dikenali dari alamat Management yang dibuka pengguna.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core import messages
from app.core.access import sessions
from app.core.access.actor import Actor
from app.core.access.guard import refuse_cross_site_write, signed_in
from app.core.database import get_db
from app.core.errors import UNAUTHENTICATED, DomainError
from app.entry.service import Choice, Credentials, Entered, LinkOffer, choose, enter_with_credentials, link_store

router = APIRouter(prefix="/v1", tags=["entry"])


MAX_CREDENTIAL_LENGTH = 128
FORWARDED_HOST = "x-forwarded-host"


class EntryIn(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_CREDENTIAL_LENGTH)]
    password: str = Field(min_length=1, max_length=MAX_CREDENTIAL_LENGTH)
    remember: bool = False
    # Kode toko, hanya diisi bila satu alamat Management dipakai beberapa toko.
    store: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)] | None = None
    # Alamat web admin kasir asal pengguna; POS yang memutuskan apakah alamat itu milik tokonya.
    admin_url: str | None = Field(None, max_length=300, pattern=r"^https?://[a-z0-9.-]+(:\d+)?$")


class ChoiceIn(BaseModel):
    token: str = Field(min_length=1, max_length=100)
    # Tambahkan toko ini ke akun yang sedang masuk di peramban ini, bukan membuat akun terpisah.
    attach: bool


class ChoiceOut(BaseModel):
    choice_token: str
    store_name: str


class LinkBusinessOut(BaseModel):
    id: str
    name: str


class LinkOfferOut(BaseModel):
    """Toko belum tertaut: pengguna memilih salah satu usaha miliknya atau membuat usaha baru."""

    link_token: str
    store_name: str
    businesses: list[LinkBusinessOut]


class LinkIn(BaseModel):
    token: str = Field(min_length=1, max_length=100)
    # Tepat satu dari dua: usaha yang sudah ada, atau nama usaha baru.
    business_id: str | None = Field(None, min_length=36, max_length=36)
    new_name: str | None = Field(None, min_length=1, max_length=120)

    @model_validator(mode="after")
    def _one_target(self) -> "LinkIn":
        self.new_name = self.new_name.strip() if self.new_name is not None else None
        if (self.business_id is None) == (not self.new_name):
            raise ValueError("choose an existing business or give a new name")
        return self


def _signed_in_account(request: Request, db: Session) -> str | None:
    token = request.cookies.get(sessions.COOKIE)
    found = sessions.find(db, token) if token else None
    return found[1] if found else None


def opened_origin(request: Request) -> str:
    """Alamat Management yang dibuka pengguna: host diteruskan server web produk, skema dibaca uvicorn dari proxy."""
    host = request.headers.get(FORWARDED_HOST) or request.headers.get("host", "")
    return f"{request.url.scheme}://{host.strip().lower()}"


def _entered(result: Entered | LinkOffer) -> Response:
    """204 untuk sesi yang siap dipakai; 200 berisi pilihan usaha tujuan bila toko belum tertaut (sesinya sudah dimulai tanpa usaha aktif)."""
    entered = result.entered if isinstance(result, LinkOffer) else result
    if isinstance(result, LinkOffer):
        offer = LinkOfferOut(link_token=result.token, store_name=result.store_name, businesses=[LinkBusinessOut(id=i, name=n) for i, n in result.businesses])
        response: Response = JSONResponse(offer.model_dump())
    else:
        response = Response(status_code=204)
    sessions.set_cookie(response, entered.token, entered.cookie_seconds)
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/session", status_code=204, responses={200: {"model": ChoiceOut | LinkOfferOut}})
async def start_session(body: EntryIn, request: Request, db: Session = Depends(get_db)) -> Response:
    """204 berarti sudah masuk; 200 berisi pilihan tambah-ke-akun bila identitas POS ini baru dan peramban sedang masuk dengan akun lain, atau pilihan usaha tujuan bila toko belum tertaut."""
    refuse_cross_site_write(request)
    signed_in = await run_in_threadpool(_signed_in_account, request, db)
    credentials = Credentials(opened_origin(request), body.store, body.username, body.password, body.remember, body.admin_url)
    result = await run_in_threadpool(enter_with_credentials, db, credentials, request.headers.get("user-agent"), signed_in)
    if isinstance(result, Choice):
        return JSONResponse(ChoiceOut(choice_token=result.token, store_name=result.store_name).model_dump(), headers={"Cache-Control": "no-store"})
    return _entered(result)


@router.post("/session/choice", status_code=204, responses={200: {"model": LinkOfferOut}})
async def answer_choice(body: ChoiceIn, request: Request, db: Session = Depends(get_db)) -> Response:
    refuse_cross_site_write(request)
    signed_in = await run_in_threadpool(_signed_in_account, request, db)
    if signed_in is None:
        raise DomainError(messages.SESSION_ENDED, UNAUTHENTICATED, "SESSION_ENDED")
    entered = await run_in_threadpool(lambda: choose(db, token=body.token, signed_in_account=signed_in, attach=body.attach, device_label=request.headers.get("user-agent")))
    return _entered(entered)


@router.post("/session/link", status_code=204)
async def link_selected_store(body: LinkIn, request: Request, actor: Actor = Depends(signed_in), db: Session = Depends(get_db)) -> Response:
    """Menautkan toko yang baru dimasuki ke usaha pilihan, lalu sesi pindah ke usaha itu."""
    refuse_cross_site_write(request)
    entered = await run_in_threadpool(
        lambda: link_store(
            db,
            token=body.token,
            account_id=actor.account_id,
            session_id=actor.session_id,
            business_id=body.business_id,
            new_name=body.new_name,
            device_label=request.headers.get("user-agent"),
        )
    )
    return _entered(entered)


@router.delete("/session", status_code=204)
def sign_out(actor: Actor = Depends(signed_in), db: Session = Depends(get_db)) -> Response:
    sessions.end(db, actor.session_id)
    db.commit()
    response = Response(status_code=204)
    sessions.clear_cookie(response)
    response.headers["Clear-Site-Data"] = '"cache", "cookies", "storage"'
    return response
