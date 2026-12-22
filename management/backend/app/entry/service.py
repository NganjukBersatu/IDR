"""Masuk dengan akun toko: POS memeriksa nama pengguna dan kata sandinya, lalu akun, usaha, dan tautan toko disiapkan di sini.

Toko yang belum tertaut tidak otomatis menjadi usaha: sesi dimulai tanpa usaha aktif, lalu pemilik memilih usaha tujuan atau membuat usaha baru
(perlu izin menautkan di POS); toko yang sudah tertaut hanya bisa dimasuki anggota usaha itu. Dua masuk pertama yang bersamaan dari toko yang sama diselesaikan constraint UNIQUE, lalu diulang sekali.
"""

import json
import secrets
from dataclasses import asdict, dataclass, field

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access import sessions
from app.core.access.permissions import ALL_KEYS
from app.core.database import act_as
from app.core.errors import CONFLICT, FORBIDDEN, UNAUTHENTICATED, DomainError
from app.entry.pos_client import PosEntry, PosStore, link_group_store, sign_in
from app.ledger import accounts

OWNER_ROLE_NAME = "Administrator Utama"
NEW_ID = text("SELECT uuidv7()")
IDENTITY = text("SELECT account_id FROM account_identities WHERE pos_store_external_id = :store AND pos_user_external_id = :user")
INSERT_ACCOUNT = text("INSERT INTO accounts (id, display_name) VALUES (:id, :name)")
INSERT_IDENTITY = text("INSERT INTO account_identities (account_id, pos_store_external_id, pos_user_external_id) VALUES (:account, :store, :user)")
ACTIVE_LINK = text("SELECT id, business_id FROM store_links WHERE pos_store_external_id = :store AND unlinked_at IS NULL")
INSERT_BUSINESS = text("INSERT INTO businesses (id, name) VALUES (:id, :name)")
INSERT_LINK = text(
    "INSERT INTO store_links (business_id, linked_by_account_id, pos_store_external_id, store_name, pos_admin_url, brand) "
    "VALUES (:business, :account, :store, :name, :admin_url, CAST(:brand AS jsonb)) RETURNING id"
)
# Toko yang pernah tertaut ke usaha ini dihidupkan lagi, supaya cabang dan data lamanya menyambung dan tidak terhitung dua kali.
REVIVE_LINK = text(
    "UPDATE store_links SET unlinked_at = NULL, store_name = :name, pos_admin_url = coalesce(:admin_url, pos_admin_url), brand = coalesce(CAST(:brand AS jsonb), brand) WHERE id = ("
    "SELECT id FROM store_links WHERE business_id = mgmt_business() AND pos_store_external_id = :store AND unlinked_at IS NOT NULL ORDER BY unlinked_at DESC, id LIMIT 1"
    ") RETURNING id"
)
# Selama dilepas kasir tidak mencatat perubahan untuk toko ini, jadi tautan yang hidup lagi menarik ulang seluruh riwayatnya sekali.
RESTART_HISTORY = text("UPDATE pos_sync_states SET synced_through = NULL WHERE store_link_id = :link AND stream = 'history'")
FORGET_FOLLOWING = text("DELETE FROM pos_sync_states WHERE store_link_id = :link AND stream = 'following'")
# Usaha tempat toko ini terakhir tertaut dan akun ini masih anggotanya; laporan lama tetap bisa dibuka setelah toko dilepas.
FORMER_BUSINESS = text(
    "SELECT l.business_id FROM store_links l JOIN business_members m ON m.business_id = l.business_id AND m.account_id = mgmt_account() AND m.revoked_at IS NULL "
    "JOIN businesses b ON b.id = l.business_id AND b.archived_at IS NULL WHERE l.pos_store_external_id = :store ORDER BY l.unlinked_at DESC, l.id LIMIT 1"
)
INSERT_OWNER_ROLE = text("INSERT INTO roles (business_id, system_key, name, permissions) VALUES (:business, 'owner', :name, :permissions) RETURNING id")
INSERT_MEMBER = text("INSERT INTO business_members (business_id, account_id, role_id) VALUES (:business, :account, :role)")
IS_MEMBER = text("SELECT 1 FROM business_members WHERE business_id = :business AND account_id = :account AND revoked_at IS NULL")
UPSERT_OUTLET = text(
    "INSERT INTO business_outlets (business_id, store_link_id, pos_outlet_external_id, name) VALUES (:business, :link, :outlet, :name) "
    "ON CONFLICT (store_link_id, pos_outlet_external_id) WHERE store_link_id IS NOT NULL DO UPDATE SET name = excluded.name "
    "WHERE business_outlets.name IS DISTINCT FROM excluded.name"
)
REFRESH_LINK = text(
    "UPDATE store_links SET store_name = :name, pos_admin_url = coalesce(:admin_url, pos_admin_url), brand = coalesce(CAST(:brand AS jsonb), brand) "
    "WHERE id = :link AND (store_name, pos_admin_url, brand) IS DISTINCT FROM (:name, coalesce(:admin_url, pos_admin_url), coalesce(CAST(:brand AS jsonb), brand))"
)
# Merek usaha diambil dari toko pertama yang bermerek dan tidak ditimpa lagi, jadi palet klien tetap walau sistem POS-nya berubah atau toko lain ditautkan.
SET_BUSINESS_BRAND = text("UPDATE businesses SET brand = CAST(:brand AS jsonb) WHERE id = mgmt_business() AND brand IS NULL AND CAST(:brand AS jsonb) IS NOT NULL")
RACE_ATTEMPTS = 2
CHOICE_TOKEN_BYTES = 32
# Pertanyaan tambah-ke-akun dijawab dengan satu ketukan; memilih usaha tujuan atau mengetik nama usaha baru perlu waktu lebih longgar.
ATTACH_CHOICE_SECONDS = 120
LINK_CHOICE_SECONDS = 600
SAVE_CHOICE = text("INSERT INTO entry_choices (id, account_id, expires_at, entry) VALUES (:id, :account, now() + make_interval(secs => :seconds), CAST(:entry AS jsonb))")
MY_BUSINESSES = text(
    "SELECT b.id, b.name FROM business_members m JOIN businesses b ON b.id = m.business_id "
    "WHERE m.account_id = mgmt_account() AND m.revoked_at IS NULL AND b.archived_at IS NULL ORDER BY b.name, b.id LIMIT :limit"
)
CAN_LINK_STORES = text(
    "SELECT 1 FROM business_members m JOIN roles r ON r.id = m.role_id AND r.business_id = m.business_id "
    "WHERE m.business_id = mgmt_business() AND m.account_id = mgmt_account() AND m.revoked_at IS NULL AND :permission = ANY(r.permissions)"
)
LINK_PERMISSION = "business.manage"
BUSINESS_LIMIT = 200
# Diambil dan dihapus sekaligus, jadi satu jawaban tidak bisa dipakai dua kali.
CLEAR_EXPIRED_CHOICES = text("DELETE FROM entry_choices WHERE account_id = mgmt_account() AND expires_at <= now()")
TAKE_CHOICE = text("DELETE FROM entry_choices WHERE id = :id AND account_id = mgmt_account() AND expires_at > now() RETURNING entry")


@dataclass(frozen=True)
class Entered:
    token: str
    cookie_seconds: int


def _brand_json(entry: PosStore) -> str | None:
    return json.dumps(entry.brand) if entry.brand is not None else None


def _account(db: Session, entry: PosEntry, attach_to: str | None) -> str:
    """Akun pemilik identitas kasir ini; identitas baru ditambahkan ke akun yang sedang masuk bila pengguna memintanya, selainnya akun baru."""
    found = db.execute(IDENTITY, {"store": entry.store_id, "user": entry.user_id}).scalar()
    if found is not None:
        return str(found)
    if attach_to is not None:
        act_as(db, account_id=attach_to, business_id=None)
        db.execute(INSERT_IDENTITY, {"account": attach_to, "store": entry.store_id, "user": entry.user_id})
        return attach_to
    account_id = str(db.execute(NEW_ID).scalar_one())
    act_as(db, account_id=account_id, business_id=None)
    db.execute(INSERT_ACCOUNT, {"id": account_id, "name": entry.user_name})
    db.execute(INSERT_IDENTITY, {"account": account_id, "store": entry.store_id, "user": entry.user_id})
    return account_id


def _create_business(db: Session, account_id: str, name: str) -> str:
    """Usaha kosong tanpa toko tertaut, dengan pembuatnya sebagai Pemilik dan bagan akun bawaan."""
    business_id = str(db.execute(NEW_ID).scalar_one())
    act_as(db, account_id=account_id, business_id=business_id)
    db.execute(INSERT_BUSINESS, {"id": business_id, "name": name})
    role_id = db.execute(INSERT_OWNER_ROLE, {"business": business_id, "name": OWNER_ROLE_NAME, "permissions": sorted(ALL_KEYS)}).scalar_one()
    db.execute(INSERT_MEMBER, {"business": business_id, "account": account_id, "role": role_id})
    accounts.seed_defaults(db)
    return business_id


def _link_store(db: Session, entry: PosStore, business_id: str, account_id: str) -> str:
    """Menautkan toko ke usaha yang konteksnya sudah disetel, lalu menyalin daftar cabangnya."""
    fields = {"business": business_id, "account": account_id, "store": entry.store_id, "name": entry.store_name, "admin_url": entry.admin_url, "brand": _brand_json(entry)}
    revived = db.execute(REVIVE_LINK, fields).scalar()
    if revived is not None:
        db.execute(RESTART_HISTORY, {"link": revived})
        db.execute(FORGET_FOLLOWING, {"link": revived})
    link_id = str(revived or db.execute(INSERT_LINK, fields).scalar_one())
    db.execute(SET_BUSINESS_BRAND, {"brand": _brand_json(entry)})
    for outlet_id, outlet_name in entry.outlets:
        db.execute(UPSERT_OUTLET, {"business": business_id, "link": link_id, "outlet": outlet_id, "name": outlet_name})
    return link_id


@dataclass(frozen=True)
class LinkOffer:
    """Toko belum tertaut: sesi sudah dimulai tanpa usaha aktif, dan pengguna memilih usaha tujuan memakai token ini."""

    entered: Entered
    token: str
    store_name: str
    businesses: tuple[tuple[str, str], ...]


def _offer_link(db: Session, entry: PosEntry, account_id: str, device_label: str | None) -> LinkOffer:
    if not entry.can_link:
        raise DomainError(messages.LINK_NOT_ALLOWED, FORBIDDEN, "LINK_NOT_ALLOWED")
    token = _save_choice(db, account_id, entry, LINK_CHOICE_SECONDS)
    businesses = tuple((str(row.id), row.name) for row in db.execute(MY_BUSINESSES, {"limit": BUSINESS_LIMIT}))
    session_token, seconds = sessions.start(db, account_id=account_id, business_id=None, store_link_id=None, device_label=device_label, remembered=entry.remembered)
    db.commit()
    return LinkOffer(Entered(session_token, seconds), token, entry.store_name, businesses)


def _prepare(db: Session, entry: PosEntry, device_label: str | None, attach_to: str | None) -> Entered | LinkOffer:
    account_id = _account(db, entry, attach_to)
    act_as(db, account_id=account_id, business_id=None)
    link = db.execute(ACTIVE_LINK, {"store": entry.store_id}).first()
    if link is None:
        former = db.execute(FORMER_BUSINESS, {"store": entry.store_id}).scalar()
        if former is None:
            return _offer_link(db, entry, account_id, device_label)
        token, seconds = sessions.start(db, account_id=account_id, business_id=str(former), store_link_id=None, device_label=device_label, remembered=entry.remembered)
        db.commit()
        return Entered(token, seconds)
    business_id, link_id = str(link.business_id), str(link.id)
    act_as(db, account_id=account_id, business_id=business_id)
    if db.execute(IS_MEMBER, {"business": business_id, "account": account_id}).first() is None:
        raise DomainError(messages.NOT_A_MEMBER, FORBIDDEN, "NOT_A_MEMBER")
    db.execute(REFRESH_LINK, {"link": link_id, "name": entry.store_name, "admin_url": entry.admin_url, "brand": _brand_json(entry)})
    db.execute(SET_BUSINESS_BRAND, {"brand": _brand_json(entry)})
    for outlet_id, outlet_name in entry.outlets:
        db.execute(UPSERT_OUTLET, {"business": business_id, "link": link_id, "outlet": outlet_id, "name": outlet_name})
    token, seconds = sessions.start(db, account_id=account_id, business_id=business_id, store_link_id=link_id, device_label=device_label, remembered=entry.remembered)
    db.commit()
    return Entered(token, seconds)


def _finish(db: Session, entry: PosEntry, device_label: str | None, attach_to: str | None) -> Entered | LinkOffer:
    for attempt in range(RACE_ATTEMPTS):
        try:
            return _prepare(db, entry, device_label, attach_to)
        except IntegrityError:
            db.rollback()
            act_as(db, account_id=None, business_id=None)
            if attempt == RACE_ATTEMPTS - 1:
                raise
        except DomainError:
            db.rollback()
            raise
    raise AssertionError("unreachable")


@dataclass(frozen=True)
class Choice:
    """Identitas kasir baru, sementara peramban sedang masuk dengan akun lain: pengguna memilih menambahkan ke akun itu atau terpisah."""

    token: str
    store_name: str


def _enter(db: Session, entry: PosEntry, device_label: str | None, signed_in_account: str | None) -> Entered | Choice | LinkOffer:
    """Hanya identitas baru di peramban yang sudah masuk yang ditanyakan, selainnya langsung masuk."""
    known = db.execute(IDENTITY, {"store": entry.store_id, "user": entry.user_id}).scalar() is not None
    db.commit()
    if known or signed_in_account is None:
        return _finish(db, entry, device_label, None)
    token = _save_choice(db, signed_in_account, entry, ATTACH_CHOICE_SECONDS)
    db.commit()
    return Choice(token, entry.store_name)


@dataclass(frozen=True)
class Credentials:
    origin: str
    store: str | None
    username: str
    # Tidak ikut tercetak bila objek ini sampai ke log atau jejak error.
    password: str = field(repr=False)
    remember: bool = False
    admin_url: str | None = None


def enter_with_credentials(db: Session, credentials: Credentials, device_label: str | None, signed_in_account: str | None) -> Entered | Choice | LinkOffer:
    """Masuk dengan akun toko; kata sandi hanya diteruskan ke POS dan tidak pernah disimpan di sini."""
    entry = sign_in(origin=credentials.origin, store=credentials.store, username=credentials.username, password=credentials.password, remember=credentials.remember, admin_url=credentials.admin_url)
    return _enter(db, entry, device_label, signed_in_account)


def add_store(db: Session, store: str, via: list[str], *, account_id: str, business_id: str) -> str:
    """Menautkan toko segrup ke usaha yang sedang dibuka; sesi yang berjalan tidak berubah."""
    found = link_group_store(store, via)
    act_as(db, account_id=account_id, business_id=business_id)
    try:
        link_id = _link_store(db, found, business_id, account_id)
        db.commit()
        return link_id
    except IntegrityError as error:
        db.rollback()
        raise DomainError(messages.STORE_ALREADY_LINKED, CONFLICT, "STORE_ALREADY_LINKED") from error


def _save_choice(db: Session, account_id: str, entry: PosEntry, seconds: int) -> str:
    """Menyimpan hasil pemeriksaan POS menunggu jawaban pengguna; token jawabannya hanya tersimpan dalam bentuk hash."""
    token = secrets.token_urlsafe(CHOICE_TOKEN_BYTES)
    act_as(db, account_id=account_id, business_id=None)
    db.execute(CLEAR_EXPIRED_CHOICES)
    db.execute(SAVE_CHOICE, {"id": sessions.hashed(token), "account": account_id, "entry": json.dumps(asdict(entry)), "seconds": seconds})
    return token


def _take_choice(db: Session, token: str, account_id: str) -> PosEntry:
    """Mengambil sekaligus menghapus jawaban tersimpan; pemanggil yang commit, supaya kegagalan setelahnya mengembalikannya."""
    act_as(db, account_id=account_id, business_id=None)
    saved = db.execute(TAKE_CHOICE, {"id": sessions.hashed(token)}).scalar()
    if saved is None:
        db.commit()
        raise DomainError(messages.CHOICE_EXPIRED, UNAUTHENTICATED, "CHOICE_EXPIRED")
    fields = dict(saved)
    fields["outlets"] = tuple((outlet_id, name) for outlet_id, name in fields["outlets"])
    return PosEntry(**fields)


def choose(db: Session, *, token: str, signed_in_account: str, attach: bool, device_label: str | None) -> Entered | LinkOffer:
    """Jawaban pilihan masuk: dipakai sekali, hanya oleh akun yang ditanya, dan hanya sebelum kedaluwarsa."""
    entry = _take_choice(db, token, signed_in_account)
    db.commit()
    return _finish(db, entry, device_label, signed_in_account if attach else None)


def link_store(db: Session, *, token: str, account_id: str, session_id: str, business_id: str | None, new_name: str | None, device_label: str | None) -> Entered:
    """Menautkan toko ke usaha pilihan pengguna atau usaha baru; semuanya dalam satu transaksi, jadi jawaban tersimpan kembali bila gagal."""
    entry = _take_choice(db, token, account_id)
    try:
        if new_name is not None:
            target = _create_business(db, account_id, new_name)
        else:
            target = str(business_id)
            act_as(db, account_id=account_id, business_id=target)
            if db.execute(CAN_LINK_STORES, {"permission": LINK_PERMISSION}).first() is None:
                raise DomainError(messages.LINK_BUSINESS_NOT_ALLOWED, FORBIDDEN, "LINK_BUSINESS_NOT_ALLOWED")
        link_id = _link_store(db, entry, target, account_id)
        act_as(db, account_id=account_id, business_id=None)
        sessions.end(db, session_id)
        session_token, seconds = sessions.start(db, account_id=account_id, business_id=target, store_link_id=link_id, device_label=device_label, remembered=entry.remembered)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise DomainError(messages.STORE_ALREADY_LINKED, CONFLICT, "STORE_ALREADY_LINKED") from error
    except DomainError:
        db.rollback()
        raise
    return Entered(session_token, seconds)
