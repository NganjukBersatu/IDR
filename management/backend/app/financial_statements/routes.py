"""Rute laporan keuangan; rentang ditulis [start, end) seperti neraca saldo, dan akun berbatas cabang wajib memilih cabangnya."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages, workbook
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.access.scope import report_outlet
from app.core.database import get_db
from app.core.errors import BAD_REQUEST, DomainError
from app.financial_statements import cash_projection, category_profit, dashboard, obligations, profit_projection, report_tables, service, setup_steps, summary
from app.financial_statements.cash_projection import CashProjection
from app.financial_statements.category_profit import CategoryProfit, CategorySales
from app.financial_statements.dashboard import Dashboard
from app.financial_statements.obligations import Obligations
from app.financial_statements.profit_projection import Assumptions, ProfitProjection
from app.financial_statements.schemas import CashFlow, EquityChanges, FinancialPosition, OperatingExpenses, ProfitAndLoss
from app.financial_statements.setup_steps import SetupStep
from app.financial_statements.summary import BusinessSummary

VIEW = "ledger.view"
# Sama dengan batas rentang neraca saldo.
MAX_RANGE_DAYS = 366 * 5
BUSINESS_NAME = text("SELECT name FROM businesses WHERE id = mgmt_business()")
router = APIRouter(prefix="/v1/financial-statements", tags=["financial-statements"])


def _range(start: date, end: date) -> None:
    if end <= start or (end - start).days > MAX_RANGE_DAYS:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "RANGE_INVALID", field="end")


@router.get("/profit-and-loss")
def profit_and_loss(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> ProfitAndLoss:
    response.headers["Cache-Control"] = "no-store"
    _range(start, end)
    return service.profit_and_loss(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))


@router.get("/profit-and-loss/export")
def export_profit_and_loss(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    report = service.profit_and_loss(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.profit_and_loss(report), f"laba-rugi-{_span(start, end)}", file_format)


@router.get("/category-profit")
def category_profit_report(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> CategoryProfit:
    response.headers["Cache-Control"] = "no-store"
    _range(start, end)
    return category_profit.category_profit(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))


def _category_sales(db: Session, actor: Actor, start: date, end: date, outlet_id: uuid.UUID | None) -> CategorySales:
    _range(start, end)
    try:
        return category_profit.category_sales(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    except category_profit.TooManyRows:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "RANGE_INVALID", field="end") from None


@router.get("/category-sales")
def category_sales_report(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> CategorySales:
    response.headers["Cache-Control"] = "no-store"
    return _category_sales(db, actor, start, end, outlet_id)


@router.get("/category-sales/export")
def export_category_sales(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    report = _category_sales(db, actor, start, end, outlet_id)
    return _export(db, report_tables.category_sales(report), f"penjualan-per-kategori-{_span(start, end)}", file_format)


@router.get("/equity-changes")
def equity_changes(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> EquityChanges:
    response.headers["Cache-Control"] = "no-store"
    _range(start, end)
    return service.equity_changes(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))


@router.get("/operating-expenses")
def operating_expenses(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> OperatingExpenses:
    response.headers["Cache-Control"] = "no-store"
    _range(start, end)
    return service.operating_expenses(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))


@router.get("/financial-position")
def financial_position(response: Response, on: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> FinancialPosition:
    response.headers["Cache-Control"] = "no-store"
    return service.financial_position(db, on=on, outlet_id=report_outlet(actor, outlet_id))


@router.get("/cash-flow")
def cash_flow(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> CashFlow:
    response.headers["Cache-Control"] = "no-store"
    _range(start, end)
    return service.cash_flow(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))


def _export(db: Session, table: workbook.Table, stem: str, file_format: workbook.FileFormat) -> Response:
    try:
        return workbook.table_file(table, db.execute(BUSINESS_NAME).scalar_one(), file_format, stem)
    except workbook.TooManyRows:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "EXPORT_TOO_LARGE", field="end") from None


def _span(start: date, end: date) -> str:
    return f"{start:%Y%m%d}-{(end - timedelta(days=1)):%Y%m%d}"


@router.get("/category-profit/export")
def export_category_profit(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    report = category_profit.category_profit(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.category_profit(report), f"laba-per-kategori-{_span(start, end)}", file_format)


@router.get("/equity-changes/export")
def export_equity_changes(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    report = service.equity_changes(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.equity_changes(report), f"perubahan-modal-{_span(start, end)}", file_format)


@router.get("/operating-expenses/export")
def export_operating_expenses(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    report = service.operating_expenses(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.operating_expenses(report), f"beban-operasional-{_span(start, end)}", file_format)


@router.get("/financial-position/export")
def export_financial_position(
    on: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    report = service.financial_position(db, on=on, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.financial_position(report), f"neraca-{on:%Y%m%d}", file_format)


@router.get("/cash-flow/export")
def export_cash_flow(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)
) -> Response:
    _range(start, end)
    report = service.cash_flow(db, start=start, end=end, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.cash_flow(report), f"arus-kas-{_span(start, end)}", file_format)


@router.get("/summary")
def business_summary(response: Response, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> BusinessSummary:
    response.headers["Cache-Control"] = "no-store"
    return summary.business_summary(db, outlet_id=report_outlet(actor, outlet_id))


@router.get("/dashboard")
def business_dashboard(response: Response, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> Dashboard:
    response.headers["Cache-Control"] = "no-store"
    return dashboard.dashboard(db, outlet_id=report_outlet(actor, outlet_id))


@router.get("/obligations")
def debts_and_receivables(response: Response, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> Obligations:
    response.headers["Cache-Control"] = "no-store"
    return obligations.obligations(db, outlet_id=report_outlet(actor, outlet_id))


@router.get("/setup-steps")
def pending_setup_steps(response: Response, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> list[SetupStep]:
    response.headers["Cache-Control"] = "no-store"
    return setup_steps.setup_steps(db, outlet_id=report_outlet(actor, outlet_id))


@router.get("/cash-projection")
def project_cash(
    response: Response,
    weeks: int = Query(8, ge=1, le=cash_projection.MAX_WEEKS),
    outlet_id: uuid.UUID | None = None,
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> CashProjection:
    response.headers["Cache-Control"] = "no-store"
    return cash_projection.cash_projection(db, weeks=weeks, outlet_id=report_outlet(actor, outlet_id))


def _assumptions(
    sales_change_percent: Decimal = Query(Decimal(0), ge=-100, le=1000, max_digits=6, decimal_places=2),
    cost_of_sales_change_percent: Decimal = Query(Decimal(0), ge=-100, le=1000, max_digits=6, decimal_places=2),
    payroll_change_percent: Decimal = Query(Decimal(0), ge=-100, le=1000, max_digits=6, decimal_places=2),
    fixed_cost_change: Decimal = Query(Decimal(0), ge=-(10**12), le=10**12, max_digits=14, decimal_places=2),
) -> Assumptions:
    return Assumptions(
        sales_change_percent=sales_change_percent,
        cost_of_sales_change_percent=cost_of_sales_change_percent,
        payroll_change_percent=payroll_change_percent,
        fixed_cost_change=fixed_cost_change,
    )


@router.get("/profit-projection")
def project_profit(
    response: Response,
    months: int = Query(3, ge=1, le=profit_projection.MAX_MONTHS),
    outlet_id: uuid.UUID | None = None,
    assumptions: Assumptions = Depends(_assumptions),
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> ProfitProjection:
    response.headers["Cache-Control"] = "no-store"
    return profit_projection.profit_projection(db, months=months, outlet_id=report_outlet(actor, outlet_id), assumptions=assumptions)


@router.get("/profit-projection/export")
def export_profit_projection(
    months: int = Query(3, ge=1, le=profit_projection.MAX_MONTHS),
    outlet_id: uuid.UUID | None = None,
    assumptions: Assumptions = Depends(_assumptions),
    file_format: workbook.FileFormat = "xlsx",
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> Response:
    report = profit_projection.profit_projection(db, months=months, outlet_id=report_outlet(actor, outlet_id), assumptions=assumptions)
    return _export(db, report_tables.profit_projection(report), f"proyeksi-laba-{report.on:%Y%m%d}", file_format)


@router.get("/cash-projection/export")
def export_cash_projection(
    weeks: int = Query(8, ge=1, le=cash_projection.MAX_WEEKS),
    outlet_id: uuid.UUID | None = None,
    file_format: workbook.FileFormat = "xlsx",
    actor: Actor = Depends(requires(VIEW)),
    db: Session = Depends(get_db),
) -> Response:
    report = cash_projection.cash_projection(db, weeks=weeks, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.cash_projection(report), f"proyeksi-kas-{report.on:%Y%m%d}", file_format)


@router.get("/obligations/export")
def export_obligations(outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires(VIEW)), db: Session = Depends(get_db)) -> Response:
    report = obligations.obligations(db, outlet_id=report_outlet(actor, outlet_id))
    return _export(db, report_tables.obligations(report), f"utang-piutang-{report.on:%Y%m%d}", file_format)
