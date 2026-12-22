"""Pengaturan usaha: nama, toko kasir yang tertaut beserta kabar sinkronnya, dan melepas toko."""

import logging

import httpx
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import live, messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import engine, get_db
from app.core.errors import CONFLICT, NOT_FOUND, SERVICE_UNAVAILABLE, DomainError
from app.core.removal import remove_unused
from app.core.settings import settings
from app.entry.pos_client import LINK_PATH, group_stores
from app.entry.service import add_store
from app.ledger import daily
from app.pos_sync import sync
from app.pos_sync.client import PosExportClient, PosSyncError

router = APIRouter(prefix="/v1/business", tags=["business"])
log = logging.getLogger("management.business")

MANAGE = "business.manage"
SERVICE_KEY_HEADER = "X-Management-Service-Key"
TIMEOUT = httpx.Timeout(5.0, connect=2.0)

BUSINESS = text("SELECT name FROM businesses WHERE id = mgmt_business()")
RENAME = text("UPDATE businesses SET name = :name WHERE id = mgmt_business()")
STORES = text(
    "SELECT l.id, l.store_name, l.linked_at, l.unlinked_at IS NULL AS linked, l.pos_store_external_id AS store, s.last_success_at, s.last_failure_at, s.last_failure_code, s.consecutive_failures, "
    "f.store_link_id IS NOT NULL AS following "
    "FROM store_links l LEFT JOIN pos_sync_states s ON s.store_link_id = l.id AND s.stream = 'history' "
    "LEFT JOIN pos_sync_states f ON f.store_link_id = l.id AND f.stream = 'following' "
    "WHERE l.business_id = mgmt_business() ORDER BY l.unlinked_at IS NOT NULL, l.linked_at, l.id"
)
STORE_OUTLETS = text(
    "SELECT o.id, o.store_link_id, o.name FROM business_outlets o WHERE o.business_id = mgmt_business() AND o.archived_at IS NULL AND o.store_link_id IS NOT NULL ORDER BY o.name, o.id"
)
UNLINK = text("UPDATE store_links SET unlinked_at = now() WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid) AND unlinked_at IS NULL RETURNING pos_store_external_id")


ACTIVE_STORE = text("SELECT id, business_id, pos_store_external_id FROM store_links WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid) AND unlinked_at IS NULL")
TRY_LOCK = text("SELECT pg_try_advisory_lock(hashtextextended(:business, 0))")
UNLOCK = text("SELECT pg_advisory_unlock(hashtextextended(:business, 0))")


DELETE_STATES = text("DELETE FROM pos_sync_states WHERE business_id = mgmt_business() AND store_link_id = CAST(:id AS uuid)")
DELETE_OUTLETS = text("DELETE FROM business_outlets WHERE business_id = mgmt_business() AND store_link_id = CAST(:id AS uuid)")
DELETE_STORE = text("DELETE FROM store_links WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid) AND unlinked_at IS NOT NULL RETURNING id")
IN_USE_STORE = text(
    "SELECT 1 FROM store_links l WHERE l.business_id = mgmt_business() AND l.id = CAST(:id AS uuid) AND (l.unlinked_at IS NULL "
    "OR EXISTS (SELECT 1 FROM pos_sync_states s WHERE s.store_link_id = l.id AND s.last_success_at IS NOT NULL))"
)


OWN_STORES = text("SELECT DISTINCT pos_store_external_id AS store, bool_or(unlinked_at IS NULL) AS linked FROM store_links WHERE business_id = mgmt_business() GROUP BY 1")


class StoreChoice(BaseModel):
    store: str
    name: str


class LinkIn(BaseModel):
    store: str = Field(min_length=1, max_length=64)


class LinkOut(BaseModel):
    id: str


class SyncOut(BaseModel):
    # False berarti masih ada data tersisa dan klien memanggil lagi.
    done: bool


class BusinessIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)


class BusinessOut(BaseModel):
    name: str


class StoreOutletOut(BaseModel):
    id: str
    name: str


class StoreOut(BaseModel):
    id: str
    name: str
    outlets: list[StoreOutletOut]
    linked_at: str
    linked: bool
    # ID toko di POS, dipakai untuk menautkannya lagi.
    store: str
    last_success_at: str | None
    failing: bool
    # Setup awal sudah tuntas; sesudahnya data mengikuti kasir otomatis tanpa tombol.
    following: bool


@router.get("")
def get_business(response: Response, _: Actor = Depends(requires("business.view")), db: Session = Depends(get_db)) -> BusinessOut:
    response.headers["Cache-Control"] = "no-store"
    return BusinessOut(name=db.execute(BUSINESS).scalar_one())


@router.patch("")
def rename_business(body: BusinessIn, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> BusinessOut:
    db.execute(RENAME, {"name": body.name.strip()})
    db.commit()
    return BusinessOut(name=body.name.strip())


@router.get("/stores")
def linked_stores(response: Response, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> list[StoreOut]:
    response.headers["Cache-Control"] = "no-store"
    outlets: dict[str, list[StoreOutletOut]] = {}
    for outlet in db.execute(STORE_OUTLETS):
        outlets.setdefault(str(outlet.store_link_id), []).append(StoreOutletOut(id=str(outlet.id), name=outlet.name))
    return [
        StoreOut(
            id=str(row.id),
            name=row.store_name,
            outlets=outlets.get(str(row.id), []),
            linked_at=row.linked_at.isoformat(),
            linked=row.linked,
            store=row.store,
            last_success_at=row.last_success_at.isoformat() if row.last_success_at else None,
            failing=(row.consecutive_failures or 0) > 0,
            following=row.following,
        )
        for row in db.execute(STORES)
    ]


def _available(db: Session) -> tuple[list[tuple[str, str]], list[str]]:
    """Toko yang bisa ditautkan (belum tertaut di usaha ini) beserta toko yang menjadi dasarnya."""
    own = {row.store: row.linked for row in db.execute(OWN_STORES)}
    db.commit()
    if not own:
        return [], []
    via = list(own)
    return [(store, name) for store, name in group_stores(via) if not own.get(store)], via


@router.get("/stores/available")
def available_stores(response: Response, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> list[StoreChoice]:
    response.headers["Cache-Control"] = "no-store"
    return [StoreChoice(store=store, name=name) for store, name in _available(db)[0]]


@router.post("/stores", status_code=201)
def link_another_store(body: LinkIn, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> LinkOut:
    """Menautkan toko segrup atau yang pernah dilepas, tanpa akun toko; daftar yang boleh dibaca ulang dari POS."""
    found, via = _available(db)
    if body.store not in {store for store, _ in found}:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "STORE_LINK_NOT_FOUND")
    return LinkOut(id=add_store(db, body.store, via, account_id=actor.account_id, business_id=str(actor.business_id)))


@router.post("/stores/{link_id}:sync")
def sync_store(link_id: str, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> SyncOut:
    """Setup awal (dan tautan yang hidup lagi) atas perintah pengguna, satu langkah per panggilan; sesudahnya data mengikuti kasir otomatis."""
    row = db.execute(ACTIVE_STORE, {"id": link_id}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "STORE_LINK_NOT_FOUND")
    link = sync.Link(str(row.id), str(row.business_id), row.pos_store_external_id)
    db.commit()
    # Kunci per usaha di koneksi tersendiri, supaya klik ganda atau dua orang tidak menulis hari yang sama bersamaan.
    with engine.connect() as lock:
        key = {"business": str(actor.business_id)}
        if not lock.execute(TRY_LOCK, key).scalar():
            raise DomainError(messages.SYNC_RUNNING, CONFLICT, "SYNC_RUNNING")
        lock.commit()
        try:
            with PosExportClient() as client:
                complete = sync.run(db, client, link)
            settled = daily.settle(db)
        except PosSyncError as error:
            log.warning("pos sync failed: link=%s code=%s", link.id, error.code)
            raise DomainError(messages.SYNC_FAILED, SERVICE_UNAVAILABLE, "SYNC_FAILED") from error
        finally:
            lock.execute(UNLOCK, key)
            lock.commit()
    live.hub.publish(link.business_id)
    return SyncOut(done=complete and settled)


@router.post("/stores/{link_id}:unlink", status_code=204)
def unlink_store(link_id: str, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    """Melepas toko: datanya tidak bisa disinkronkan lagi; data yang sudah masuk tetap ada untuk laporan lama.

    Tanda aktif di POS dihapus sesudah commit, di luar transaksi. Bila POS sedang tidak terjangkau, tandanya tertinggal dan dicatat
    sebagai peringatan; dampaknya tidak ada, karena sinkronisasi hanya membaca tautan aktif di sini.
    """
    store = db.execute(UNLINK, {"id": link_id}).scalar()
    if store is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "STORE_LINK_NOT_FOUND")
    db.commit()
    try:
        answer = httpx.delete(settings.pos_api_url + LINK_PATH.format(store=store), headers={SERVICE_KEY_HEADER: settings.pos_service_key}, timeout=TIMEOUT)
        if answer.status_code >= 300:
            log.warning("pos unlink refused: link=%s status=%s", link_id, answer.status_code)
    except httpx.HTTPError as error:
        log.warning("pos unlink unreachable: link=%s error=%s", link_id, type(error).__name__)
    return Response(status_code=204)


@router.delete("/stores/{link_id}", status_code=204)
def delete_store(link_id: str, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    """Menghapus toko yang salah ditautkan; toko yang datanya sudah pernah masuk hanya bisa dilepas, supaya riwayat tetap utuh."""
    if db.execute(IN_USE_STORE, {"id": link_id}).first() is not None:
        raise DomainError(messages.RECORD_IN_USE, CONFLICT, "RECORD_IN_USE")
    key = {"id": link_id}
    remove_unused(db, (DELETE_STORE, key), before=[(DELETE_STATES, key), (DELETE_OUTLETS, key)])
    return Response(status_code=204)
