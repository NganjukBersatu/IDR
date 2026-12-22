"""Panduan halaman yang disunting anggota usaha; halaman tanpa baris memakai panduan bawaan di web."""

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.versioning import etag, stale
from app.page_guides.schemas import GuideCreate, GuideOut, GuideUpdate

# Jumlah halaman produk jauh di bawah ini; batasnya mencegah satu usaha menimbun baris lewat kunci karangan.
GUIDE_LIMIT = 200
ONE = text("SELECT page_key, body, version FROM page_guides WHERE business_id = :business AND page_key = :key")
COUNT = text("SELECT count(*) FROM page_guides WHERE business_id = :business")
INSERT = text("INSERT INTO page_guides (business_id, updated_by_account_id, page_key, body) VALUES (:business, :account, :key, :body) RETURNING page_key, body, version")
UPDATE = text(
    "UPDATE page_guides SET body = :body, updated_by_account_id = :account, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND page_key = :key AND version = :version RETURNING page_key, body, version"
)
DELETE = text("DELETE FROM page_guides WHERE business_id = :business AND page_key = :key AND version = :version RETURNING id")


def _out(row: Row[tuple[object, ...]]) -> GuideOut:
    return GuideOut(page_key=row.page_key, body=row.body, etag=etag(row.version))


def get(db: Session, actor: Actor, page_key: str) -> GuideOut:
    row = db.execute(ONE, {"business": actor.business_id, "key": page_key}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAGE_GUIDE_NOT_FOUND")
    return _out(row)


def create(db: Session, actor: Actor, body: GuideCreate) -> GuideOut:
    if db.execute(COUNT, {"business": actor.business_id}).scalar_one() >= GUIDE_LIMIT:
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "PAGE_GUIDE_LIMIT", "page_key")
    try:
        row = db.execute(INSERT, {"business": actor.business_id, "account": actor.account_id, "key": body.page_key, "body": body.body}).one()
    except IntegrityError as error:
        db.rollback()
        # Orang lain lebih dulu menyimpan panduan halaman ini; layar memuat ulang lalu menyunting versinya.
        raise DomainError(messages.VERSION_STALE, CONFLICT, "PAGE_GUIDE_EXISTS") from error
    db.commit()
    return _out(row)


def update(db: Session, actor: Actor, page_key: str, version: int, body: GuideUpdate) -> GuideOut:
    row = db.execute(UPDATE, {"business": actor.business_id, "account": actor.account_id, "key": page_key, "version": version, "body": body.body}).first()
    if row is None:
        get(db, actor, page_key)
        raise stale()
    db.commit()
    return _out(row)


def delete(db: Session, actor: Actor, page_key: str, version: int) -> None:
    """Menghapus suntingan mengembalikan halaman itu ke panduan bawaan."""
    if db.execute(DELETE, {"business": actor.business_id, "key": page_key, "version": version}).first() is None:
        get(db, actor, page_key)
        raise stale()
    db.commit()
