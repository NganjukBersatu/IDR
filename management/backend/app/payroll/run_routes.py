"""Rute penyusunan gaji; slip berisi data gaji rahasia, jadi semua jawaban tidak disimpan cache."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.ledger import accounts
from app.payroll import run_approval, run_payments, runs
from app.payroll.employee_routes import MANAGE, reader
from app.payroll.run_payments import PaymentCreate, PaymentList, PaymentOut
from app.payroll.run_schemas import FundAccountOut, RunCreate, RunOut, RunPage

router = APIRouter(prefix="/v1/payroll-runs", tags=["payroll-runs"])
APPROVE = "payroll.approve"


def _single(response: Response, run: RunOut) -> RunOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = run.etag
    return run


@router.get("")
def list_runs(
    response: Response,
    outlet_id: UUID | None = None,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(reader),
    db: Session = Depends(get_db),
) -> RunPage:
    response.headers["Cache-Control"] = "no-store"
    return runs.list_page(db, actor, outlet_id=outlet_id, size=page_size(size), page_token=page_token)


@router.post("", status_code=201)
def create_run(body: RunCreate, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> RunOut:
    """Periode yang bertumpuk dengan penyusunan lain di cabang yang sama ditolak, jadi kiriman ganda tidak membuat dua draf."""
    return _single(response, runs.create(db, actor, body))


@router.get("/fund-accounts")
def list_fund_accounts(response: Response, _actor: Actor = Depends(requires(APPROVE)), db: Session = Depends(get_db)) -> list[FundAccountOut]:
    """Akun kas yang boleh dipilih sebagai sumber pembayaran gaji, untuk peran yang membayar gaji tanpa melihat pembukuan."""
    response.headers["Cache-Control"] = "no-store"
    found = accounts.cash_accounts(db)
    db.commit()
    return [FundAccountOut(id=account_id, name=name) for account_id, name in found]


@router.get("/{run_id}")
def get_run(run_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> RunOut:
    return _single(response, runs.get(db, actor, run_id))


@router.post("/{run_id}:recalculate")
def recalculate_run(run_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> RunOut:
    """Membaca ulang absensi, lembur, tarif, dan aturan terbaru; hanya untuk draf."""
    return _single(response, runs.recalculate(db, actor, run_id, version))


@router.post("/{run_id}:approve")
def approve_run(run_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(APPROVE)), db: Session = Depends(get_db)) -> RunOut:
    """Menulis jurnal gaji; hanya bila semua slip lengkap isiannya."""
    return _single(response, run_approval.approve(db, actor, run_id, version))


@router.post("/{run_id}:void")
def void_run(run_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(APPROVE)), db: Session = Depends(get_db)) -> RunOut:
    return _single(response, run_approval.void(db, actor, run_id, version))


@router.get("/{run_id}/payments")
def list_payments(run_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> PaymentList:
    response.headers["Cache-Control"] = "no-store"
    return run_payments.list_for(db, actor, run_id)


@router.post("/{run_id}/payments", status_code=201)
def create_payment(
    run_id: UUID,
    body: PaymentCreate,
    response: Response,
    key: str = Depends(idempotency_key),
    actor: Actor = Depends(requires(APPROVE)),
    db: Session = Depends(get_db),
) -> PaymentOut:
    response.headers["Cache-Control"] = "no-store"
    return run_payments.create(db, actor, run_id, body, key)


@router.post("/{run_id}/payments/{payment_id}:void")
def void_payment(run_id: UUID, payment_id: UUID, response: Response, actor: Actor = Depends(requires(APPROVE)), db: Session = Depends(get_db)) -> PaymentOut:
    response.headers["Cache-Control"] = "no-store"
    return run_payments.void(db, actor, run_id, payment_id)
