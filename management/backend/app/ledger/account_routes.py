"""Rute bagan akun: daftar, saran kode, ambil satu, tambah, ubah, dan hapus."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.ledger import account_service, accounts
from app.ledger.schemas import AccountCreate, AccountDetailOut, AccountKind, AccountOut, AccountPatch

router = APIRouter()

VIEW = "ledger.view"
MANAGE_ACCOUNTS = "ledger.accounts"
LIST = text("SELECT id, code, name, kind, system_key, origin_type, archived_at IS NOT NULL AS archived FROM ledger_accounts WHERE business_id = mgmt_business() ORDER BY code, id")


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/accounts")
def list_accounts(response: Response, _: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> list[AccountOut]:
    _no_store(response)
    accounts.seed_defaults(db)
    db.commit()
    return [account_service.to_out(row) for row in db.execute(LIST)]


@router.get("/accounts/next-code")
def suggested_code(response: Response, kind: AccountKind = Query(...), _: Actor = Depends(requires(MANAGE_ACCOUNTS)), db: Session = Depends(get_db)) -> dict[str, str]:
    _no_store(response)
    return {"code": accounts.next_code(db, kind)}


@router.get("/accounts/{account_id}")
def get_account(account_id: uuid.UUID, response: Response, _: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> AccountDetailOut:
    _no_store(response)
    return account_service.get(db, str(account_id))


@router.post("/accounts", status_code=201)
def create_account(body: AccountCreate, response: Response, _: Actor = Depends(requires(MANAGE_ACCOUNTS)), db: Session = Depends(get_db)) -> AccountDetailOut:
    _no_store(response)
    account_id = account_service.create(db, name=body.name, kind=body.kind, code=body.code, origin_id=str(uuid.uuid4()))
    db.commit()
    return account_service.get(db, account_id)


@router.patch("/accounts/{account_id}")
def change_account(account_id: uuid.UUID, body: AccountPatch, response: Response, _: Actor = Depends(requires(MANAGE_ACCOUNTS)), db: Session = Depends(get_db)) -> AccountDetailOut:
    _no_store(response)
    return account_service.change(db, str(account_id), body)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: uuid.UUID, _: Actor = Depends(requires(MANAGE_ACCOUNTS)), db: Session = Depends(get_db)) -> Response:
    account_service.remove(db, str(account_id))
    return Response(status_code=204)
