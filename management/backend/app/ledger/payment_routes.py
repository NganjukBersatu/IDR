"""Metode bayar kasir dan akun tujuannya: owner boleh memilih rekening lain dan menambah rekening; tanpa pilihan, bawaannya tetap berlaku."""

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.errors import BAD_REQUEST, NOT_FOUND, DomainError
from app.ledger import accounts, daily, recompute

router = APIRouter(prefix="/v1/ledger", tags=["ledger"])

MANAGE = "ledger.accounts"
CASH_METHOD_CODE = "tunai"
RECOMPUTE_BATCH = 1000

METHODS = text(
    "SELECT m.id, m.label, m.code, m.fee_percent, m.active, o.name AS outlet_name, p.account_id FROM pos_payment_methods m "
    "JOIN business_outlets o ON o.business_id = m.business_id AND o.id = m.outlet_id "
    "LEFT JOIN payment_method_accounts p ON p.business_id = m.business_id AND p.payment_method_id = m.id "
    "WHERE m.business_id = mgmt_business() ORDER BY o.name, m.label, m.id LIMIT 500"
)
METHOD = text("SELECT id, outlet_id, pos_payment_method_external_id FROM pos_payment_methods WHERE business_id = mgmt_business() AND id = CAST(:id AS uuid)")
SET_ACCOUNT = text(
    "INSERT INTO payment_method_accounts (business_id, payment_method_id, account_id) VALUES (mgmt_business(), CAST(:method AS uuid), CAST(:account AS uuid)) "
    "ON CONFLICT (business_id, payment_method_id) DO UPDATE SET account_id = excluded.account_id, updated_at = now()"
)
RESET_ACCOUNT = text("DELETE FROM payment_method_accounts WHERE business_id = mgmt_business() AND payment_method_id = CAST(:method AS uuid)")
# Hari yang penjualannya memakai metode ini disusun ulang, supaya riwayat ikut pindah ke rekening yang dipilih.
SALE_DAYS = text(
    "SELECT DISTINCT s.outlet_id, s.business_day FROM pos_daily_summaries s JOIN pos_daily_figures f ON f.summary_id = s.id "
    "WHERE s.business_id = mgmt_business() AND s.outlet_id = :outlet AND f.figure = 'sale' AND f.ref_external_id = :method ORDER BY 2"
)


class CashAccountOut(BaseModel):
    id: str
    name: str


class PaymentMethodOut(BaseModel):
    id: str
    outlet_name: str
    label: str
    fee_percent: str
    active: bool
    account_id: str
    chosen: bool


class PaymentMethodsOut(BaseModel):
    methods: list[PaymentMethodOut]
    cash_accounts: list[CashAccountOut]


class AccountChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Kosong berarti kembali ke bawaan.
    account_id: str | None = Field(None, min_length=36, max_length=36)


class CashAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)


@router.get("/payment-methods")
def payment_methods(response: Response, _: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)) -> PaymentMethodsOut:
    response.headers["Cache-Control"] = "no-store"
    cash = accounts.cash_accounts(db)
    defaults = accounts.system(db, {"cash_drawer", "bank"})
    db.commit()
    methods = [
        PaymentMethodOut(
            id=str(row.id),
            outlet_name=row.outlet_name,
            label=row.label,
            fee_percent=f"{row.fee_percent:.3f}",
            active=row.active,
            account_id=str(row.account_id) if row.account_id else defaults["cash_drawer" if row.code == CASH_METHOD_CODE else "bank"],
            chosen=row.account_id is not None,
        )
        for row in db.execute(METHODS)
    ]
    return PaymentMethodsOut(methods=methods, cash_accounts=[CashAccountOut(id=account_id, name=name) for account_id, name in cash])


@router.put("/payment-methods/{method_id}", status_code=204)
def choose_account(method_id: str, body: AccountChoice, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    method = db.execute(METHOD, {"id": method_id}).first()
    if method is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYMENT_METHOD_NOT_FOUND")
    if body.account_id is None:
        db.execute(RESET_ACCOUNT, {"method": method_id})
    else:
        if body.account_id not in {account_id for account_id, _name in accounts.cash_accounts(db)}:
            raise DomainError(messages.ACCOUNT_NOT_CASH, BAD_REQUEST, "ACCOUNT_NOT_CASH", field="account_id")
        db.execute(SET_ACCOUNT, {"method": method_id, "account": body.account_id})
    days = [(str(row.outlet_id), row.business_day) for row in db.execute(SALE_DAYS, {"outlet": method.outlet_id, "method": method.pos_payment_method_external_id})]
    for offset in range(0, len(days), RECOMPUTE_BATCH):
        recompute.request_recompute(db, days[offset : offset + RECOMPUTE_BATCH])
    db.commit()
    daily.settle(db)
    return Response(status_code=204)


@router.get("/cash-accounts")
def list_cash_accounts(response: Response, _: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)) -> list[CashAccountOut]:
    """Akun uang yang boleh dipilih sebagai sumber atau tujuan dana di semua modul; jumlahnya kecil, jadi tanpa halaman."""
    response.headers["Cache-Control"] = "no-store"
    found = accounts.cash_accounts(db)
    db.commit()
    return [CashAccountOut(id=account_id, name=name) for account_id, name in found]


@router.post("/cash-accounts", status_code=201)
def add_cash_account(body: CashAccountIn, _: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> CashAccountOut:
    """Rekening atau dompet digital baru milik usaha; muncul sebagai pilihan akun uang di semua modul."""
    account_id = accounts.ensure_for(db, origin_type="cash_account", origin_id=str(uuid.uuid4()), name=body.name, kind="asset")
    db.commit()
    return CashAccountOut(id=account_id, name=body.name.strip())
