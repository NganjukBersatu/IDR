"""Rute saldo awal; simpan pertama tanpa If-Match, simpan berikutnya wajib menyebut versi yang dilihat layar."""

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.versioning import expected_version
from app.opening_balances import service
from app.opening_balances.service import OpeningBalancesOut, OpeningBalancesWrite

router = APIRouter(prefix="/v1/opening-balances", tags=["opening-balances"])


def _optional_version(if_match: str | None = Header(None, alias="If-Match")) -> int | None:
    return None if if_match is None else expected_version(if_match)


def _answer(response: Response, result: OpeningBalancesOut) -> OpeningBalancesOut:
    response.headers["Cache-Control"] = "no-store"
    if result.etag:
        response.headers["ETag"] = result.etag
    return result


@router.get("")
def get_opening_balances(response: Response, _actor: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)) -> OpeningBalancesOut:
    return _answer(response, service.get(db))


@router.put("")
def save_opening_balances(
    body: OpeningBalancesWrite,
    response: Response,
    version: int | None = Depends(_optional_version),
    actor: Actor = Depends(requires("ledger.record")),
    db: Session = Depends(get_db),
) -> OpeningBalancesOut:
    return _answer(response, service.save(db, actor, body, version))
