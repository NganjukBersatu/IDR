"""Rute pajak penjualan: rekap per masa pajak (izin lihat pembukuan) dan setoran ke daerah (izin kelola pajak)."""

import uuid
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.access.scope import report_outlet
from app.core.database import get_db
from app.core.errors import BAD_REQUEST, DomainError
from app.core.idempotency import idempotency_key
from app.core.paging import page_size
from app.sales_tax import service, simulation
from app.sales_tax.schemas import PaymentCreate, PaymentOut, PaymentPage, TaxYear
from app.sales_tax.simulation import TaxSimulation

VIEW = "ledger.view"
MANAGE = "tax.manage"
KNOWN_SIMULATION_PARAMS = frozenset({"outlet_id", "monthly_sales", "rates", "menu_prices"})
MAX_RATES = 5
MAX_PRICES = 10
MAX_PRICE = Decimal(1_000_000_000)
router = APIRouter(prefix="/v1/sales-tax", tags=["sales-tax"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/periods")
def tax_periods(
    response: Response,
    year: int = Query(ge=2000, le=2100),
    outlet_id: uuid.UUID | None = None,
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> TaxYear:
    _no_store(response)
    return service.tax_year(db, year=year, outlet_id=report_outlet(actor, outlet_id))


@router.get("/simulation")
def tax_simulation(
    request: Request,
    response: Response,
    outlet_id: uuid.UUID | None = None,
    monthly_sales: Annotated[Decimal | None, Query(ge=0, max_digits=15, decimal_places=2)] = None,
    rates: Annotated[list[Decimal], Query(max_length=MAX_RATES)] = [],  # noqa: B006
    menu_prices: Annotated[list[Decimal], Query(max_length=MAX_PRICES)] = [],  # noqa: B006
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> TaxSimulation:
    unknown = set(request.query_params) - KNOWN_SIMULATION_PARAMS
    if unknown:
        raise DomainError(messages.PARAMETER_UNKNOWN, BAD_REQUEST, "PARAMETER_UNKNOWN", field=sorted(unknown)[0])
    _no_store(response)
    if any(not 0 <= rate <= 100 or rate.as_tuple().exponent < -2 for rate in rates):  # type: ignore[operator]
        raise DomainError(messages.TAX_RATE_INVALID, BAD_REQUEST, "TAX_RATE_INVALID", field="rates")
    if any(not 0 < price <= MAX_PRICE or price.as_tuple().exponent < -2 for price in menu_prices):  # type: ignore[operator]
        raise DomainError(messages.TAX_PRICE_INVALID, BAD_REQUEST, "TAX_PRICE_INVALID", field="menu_prices")
    return simulation.simulate(db, outlet_id=report_outlet(actor, outlet_id), monthly_sales=monthly_sales, rates=rates, prices=menu_prices)


@router.get("/payments")
def list_payments(
    response: Response,
    outlet_id: UUID | None = None,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> PaymentPage:
    _no_store(response)
    return service.list_page(db, actor, outlet_id=outlet_id, size=page_size(size), page_token=page_token)


@router.post("/payments", status_code=201)
def create_payment(body: PaymentCreate, response: Response, key: str = Depends(idempotency_key), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> PaymentOut:
    _no_store(response)
    return service.create(db, actor, body, key)


@router.get("/payments/{payment_id}")
def get_payment(payment_id: UUID, response: Response, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> PaymentOut:
    _no_store(response)
    return service.get(db, actor, payment_id)


@router.post("/payments/{payment_id}:void")
def void_payment(payment_id: UUID, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> PaymentOut:
    _no_store(response)
    return service.void(db, actor, payment_id)
