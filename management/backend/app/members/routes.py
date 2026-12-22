"""Peran dan anggota usaha: pemilik mengundang pengguna kasir tokonya, memberi peran berizin, membatasi cabang, dan mencabut akses.

Orang yang diundang memakai identitas kasirnya sendiri: akun Management untuknya dibuat saat diundang (bila belum ada), lalu ia masuk
di halaman masuk Management dengan akun kasirnya. Peran Pemilik selalu memegang semua izin dan tidak bisa diubah, dan usaha tidak pernah
ditinggal tanpa pemilik.
"""

import logging

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.access.permissions import ALL_KEYS, GROUPS, OWNER_ROLE_KEY
from app.core.database import act_as, get_db
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, SERVICE_UNAVAILABLE, DomainError
from app.members.schemas import CandidateOut, MemberIn, MemberOut, MemberPatch, PermissionGroupOut, PermissionOut, RoleIn, RoleOut
from app.pos_sync import sync
from app.pos_sync.client import PosExportClient, PosSyncError

router = APIRouter(prefix="/v1", tags=["members"])
log = logging.getLogger("management.members")

MANAGE = "member.manage"

ROLES = text(
    "SELECT r.id, r.name, r.system_key, r.permissions, (SELECT count(*) FROM business_members m WHERE m.business_id = r.business_id "
    "AND m.role_id = r.id AND m.revoked_at IS NULL) AS members FROM roles r WHERE r.business_id = mgmt_business() AND r.archived_at IS NULL "
    "ORDER BY r.system_key NULLS LAST, r.name, r.id"
)
ROLE = text("SELECT id, system_key FROM roles WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid) AND archived_at IS NULL")
INSERT_ROLE = text("INSERT INTO roles (business_id, name, permissions) VALUES (mgmt_business(), :name, :permissions) RETURNING id")
UPDATE_ROLE = text("UPDATE roles SET name = :name, permissions = :permissions WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid)")
MEMBERS = text(
    "SELECT m.id, m.account_id, a.display_name, m.role_id, r.name AS role_name, r.system_key, m.outlet_ids FROM business_members m "
    "JOIN roles r ON r.business_id = m.business_id AND r.id = m.role_id LEFT JOIN accounts a ON a.id = m.account_id "
    "WHERE m.business_id = mgmt_business() AND m.revoked_at IS NULL ORDER BY r.system_key NULLS LAST, a.display_name, m.id"
)
# Nama anggota lain dibaca lewat identitas kasirnya, karena RLS akun hanya memperlihatkan akun sendiri.
MEMBER_NAMES = text(
    "SELECT i.account_id, u.name FROM account_identities i JOIN store_links l ON l.pos_store_external_id = i.pos_store_external_id "
    "AND l.business_id = mgmt_business() AND l.unlinked_at IS NULL JOIN pos_users u ON u.business_id = l.business_id AND u.store_link_id = l.id "
    "AND u.pos_user_external_id = i.pos_user_external_id WHERE i.account_id = ANY(CAST(:accounts AS uuid[]))"
)
MEMBER = text(
    "SELECT m.id, m.account_id, r.system_key FROM business_members m JOIN roles r ON r.business_id = m.business_id AND r.id = m.role_id "
    "WHERE m.business_id = mgmt_business() AND m.id = CAST(:id AS uuid) AND m.revoked_at IS NULL"
)
OWNERS = text(
    "SELECT count(*) FROM business_members m JOIN roles r ON r.business_id = m.business_id AND r.id = m.role_id "
    "WHERE m.business_id = mgmt_business() AND m.revoked_at IS NULL AND r.system_key = 'owner'"
)
# Satu usaha menautkan sedikit toko; batasnya menjaga satu permintaan tetap terukur.
ACTIVE_STORES = text("SELECT id, business_id, pos_store_external_id FROM store_links WHERE business_id = mgmt_business() AND unlinked_at IS NULL ORDER BY id LIMIT 20")
CANDIDATES = text(
    "SELECT u.id, u.name, u.outlet_id, u.management_access FROM pos_users u JOIN store_links l ON l.business_id = u.business_id AND l.id = u.store_link_id AND l.unlinked_at IS NULL "
    "WHERE u.business_id = mgmt_business() AND u.active AND NOT EXISTS (SELECT 1 FROM account_identities i JOIN business_members m "
    "ON m.account_id = i.account_id AND m.business_id = u.business_id AND m.revoked_at IS NULL WHERE i.pos_store_external_id = l.pos_store_external_id "
    "AND i.pos_user_external_id = u.pos_user_external_id) ORDER BY u.management_access DESC, u.name, u.id LIMIT 500"
)
POS_USER = text(
    "SELECT u.name, u.pos_user_external_id, l.pos_store_external_id FROM pos_users u JOIN store_links l ON l.business_id = u.business_id "
    "AND l.id = u.store_link_id AND l.unlinked_at IS NULL WHERE u.business_id = mgmt_business() AND u.id = CAST(:id AS uuid) AND u.active"
)
IDENTITY = text("SELECT account_id FROM account_identities WHERE pos_store_external_id = :store AND pos_user_external_id = :user")
NEW_ID = text("SELECT uuidv7()")
INSERT_ACCOUNT = text("INSERT INTO accounts (id, display_name) VALUES (:id, :name)")
INSERT_IDENTITY = text("INSERT INTO account_identities (account_id, pos_store_external_id, pos_user_external_id) VALUES (:account, :store, :user)")
INSERT_MEMBER = text("INSERT INTO business_members (business_id, account_id, role_id, outlet_ids) VALUES (mgmt_business(), :account, CAST(:role AS uuid), CAST(:outlets AS uuid[])) RETURNING id")
UPDATE_MEMBER = text("UPDATE business_members SET role_id = CAST(:role AS uuid), outlet_ids = CAST(:outlets AS uuid[]) WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid)")
REVOKE_MEMBER = text("UPDATE business_members SET revoked_at = now() WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid)")
OUTLETS = text("SELECT id FROM business_outlets WHERE business_id = mgmt_business() AND id = ANY(CAST(:ids AS uuid[]))")


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _permissions(keys: list[str]) -> list[str]:
    unknown = set(keys) - ALL_KEYS
    if unknown:
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "PERMISSION_UNKNOWN", field="permissions")
    return sorted(set(keys))


def _outlets(db: Session, ids: list[str]) -> list[str]:
    """Kosong berarti semua cabang; cabang yang tidak dikenal usaha ini ditolak."""
    unique = sorted(set(ids))
    found: set[str] = {str(row.id) for row in db.execute(OUTLETS, {"ids": unique})} if unique else set()
    if found != set(unique):
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", field="outlet_ids")
    return unique


def _editable_role(db: Session, role_id: str) -> None:
    role = db.execute(ROLE, {"id": role_id}).first()
    if role is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ROLE_NOT_FOUND", field="role_id")


@router.get("/permissions")
def permission_catalog(_: Actor = Depends(requires(MANAGE))) -> list[PermissionGroupOut]:
    return [PermissionGroupOut(key=group.key, label=group.label, permissions=[PermissionOut(key=p.key, label=p.label, explanation=p.explanation) for p in group.permissions]) for group in GROUPS]


@router.get("/roles")
def list_roles(response: Response, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> list[RoleOut]:
    _no_store(response)
    return [
        RoleOut(id=str(row.id), name=row.name, owner=row.system_key == OWNER_ROLE_KEY, permissions=sorted(ALL_KEYS) if row.system_key == OWNER_ROLE_KEY else list(row.permissions), members=row.members)
        for row in db.execute(ROLES)
    ]


@router.post("/roles", status_code=201)
def create_role(body: RoleIn, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> RoleOut:
    permissions = _permissions(body.permissions)
    role_id = db.execute(INSERT_ROLE, {"name": body.name.strip(), "permissions": permissions}).scalar_one()
    db.commit()
    return RoleOut(id=str(role_id), name=body.name.strip(), owner=False, permissions=permissions, members=0)


@router.put("/roles/{role_id}")
def change_role(role_id: str, body: RoleIn, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> RoleOut:
    role = db.execute(ROLE, {"id": role_id}).first()
    if role is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ROLE_NOT_FOUND")
    if role.system_key == OWNER_ROLE_KEY:
        raise DomainError(messages.OWNER_ROLE_FIXED, CONFLICT, "OWNER_ROLE_FIXED")
    permissions = _permissions(body.permissions)
    db.execute(UPDATE_ROLE, {"id": role_id, "name": body.name.strip(), "permissions": permissions})
    db.commit()
    return next(item for item in list_roles(Response(), _, db) if item.id == str(role.id))


@router.get("/members")
def list_members(response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> list[MemberOut]:
    _no_store(response)
    rows = db.execute(MEMBERS).all()
    names = {str(row.account_id): row.name for row in db.execute(MEMBER_NAMES, {"accounts": [str(row.account_id) for row in rows]})}
    return [
        MemberOut(
            id=str(row.id),
            account_id=str(row.account_id),
            name=row.display_name or names.get(str(row.account_id), ""),
            role_id=str(row.role_id),
            role_name=row.role_name,
            owner=row.system_key == OWNER_ROLE_KEY,
            outlet_ids=[str(outlet) for outlet in row.outlet_ids],
            you=str(row.account_id) == actor.account_id,
        )
        for row in rows
    ]


@router.get("/members/candidates")
def member_candidates(response: Response, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> list[CandidateOut]:
    _no_store(response)
    return [CandidateOut(pos_user_id=str(row.id), name=row.name, outlet_id=str(row.outlet_id) if row.outlet_id else None, management_access=row.management_access) for row in db.execute(CANDIDATES)]


@router.post("/members/candidates:refresh", status_code=204)
def refresh_candidates(_: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    """Mengambil pengguna kasir terbaru saat halaman Anggota dibuka, supaya izin yang baru diberi di kasir langsung terlihat."""
    links = [sync.Link(str(row.id), str(row.business_id), row.pos_store_external_id) for row in db.execute(ACTIVE_STORES)]
    db.commit()
    try:
        with PosExportClient() as client:
            for link in links:
                sync.refresh_users(db, client, link)
    except PosSyncError as error:
        log.warning("cashier users refresh failed: code=%s", error.code)
        raise DomainError(messages.SYNC_FAILED, SERVICE_UNAVAILABLE, "SYNC_FAILED") from error
    return Response(status_code=204)


@router.post("/members", status_code=204)
def invite(body: MemberIn, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    """Mengundang pengguna kasir sebagai anggota; akunnya dibuat dari identitas kasirnya bila belum pernah masuk."""
    user = db.execute(POS_USER, {"id": body.pos_user_id}).first()
    if user is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "POS_USER_NOT_FOUND", field="pos_user_id")
    _editable_role(db, body.role_id)
    outlets = _outlets(db, body.outlet_ids)
    account_id = db.execute(IDENTITY, {"store": user.pos_store_external_id, "user": user.pos_user_external_id}).scalar()
    if account_id is None:
        account_id = str(db.execute(NEW_ID).scalar_one())
        act_as(db, account_id=account_id, business_id=actor.business_id)
        db.execute(INSERT_ACCOUNT, {"id": account_id, "name": user.name})
        db.execute(INSERT_IDENTITY, {"account": account_id, "store": user.pos_store_external_id, "user": user.pos_user_external_id})
        act_as(db, account_id=actor.account_id, business_id=actor.business_id)
    try:
        db.execute(INSERT_MEMBER, {"account": str(account_id), "role": body.role_id, "outlets": outlets})
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise DomainError(messages.ALREADY_MEMBER, CONFLICT, "ALREADY_MEMBER") from error
    return Response(status_code=204)


def _keeps_an_owner(db: Session, member_id: str, losing_owner: bool) -> None:
    member = db.execute(MEMBER, {"id": member_id}).first()
    if member is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "MEMBER_NOT_FOUND")
    if member.system_key == OWNER_ROLE_KEY and losing_owner and db.execute(OWNERS).scalar_one() <= 1:
        raise DomainError(messages.LAST_OWNER, CONFLICT, "LAST_OWNER")


@router.put("/members/{member_id}", status_code=204)
def change_member(member_id: str, body: MemberPatch, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    role = db.execute(ROLE, {"id": body.role_id}).first()
    if role is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ROLE_NOT_FOUND", field="role_id")
    _keeps_an_owner(db, member_id, losing_owner=role.system_key != OWNER_ROLE_KEY)
    db.execute(UPDATE_MEMBER, {"id": member_id, "role": body.role_id, "outlets": _outlets(db, body.outlet_ids)})
    db.commit()
    return Response(status_code=204)


@router.delete("/members/{member_id}", status_code=204)
def revoke_member(member_id: str, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    """Akses hilang di permintaan berikutnya orang itu, karena keanggotaan diperiksa di setiap permintaan."""
    _keeps_an_owner(db, member_id, losing_owner=True)
    db.execute(REVOKE_MEMBER, {"id": member_id})
    db.commit()
    return Response(status_code=204)
