"""Every cash session with its reconciliation; the figures come from app.core.finance.session_totals."""
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.branches import outlet_name
from app.core.business_days import sessions_in
from app.core.errors import DomainError
from app.core.finance.session_rows import SessionHistoryRowOut, row_out, rows_of
from app.core.finance.session_totals import totals_for, totals_of
from app.core.orders import reading as order_reading
from app.core.orders.order_schemas import order_out
from app.models.cash_session import CashSession
from app.models.order import Order
from web.management.reports.common import month_to_date
from web.management.session_history import repository
from web.management.session_history.schemas import (
    SessionDayOut,
    SessionDayPageOut,
    SessionHistoryPageOut,
    SessionOrderDetailOut,
    SoldItemOut,
    SoldItemPageOut,
)

NOT_FOUND = 404
SESSION_NOT_FOUND = "Sesi tidak ditemukan."
ORDER_NOT_FOUND = "Transaksi tidak ditemukan."


def page(
    db: Session,
    start: date | None,
    end: date | None,
    outlet_id: str | None,
    running: bool | None,
    search: str | None,
    sort: str | None,
    number: int,
    size: int,
) -> SessionHistoryPageOut:
    start, end = month_to_date(start, end)
    found, total = repository.page_of(db, start, end, outlet_id, running, (search or "").strip() or None, sort, number, size)
    return SessionHistoryPageOut(
        start=start,
        end=end,
        items=rows_of(db, found),
        total=total,
        page=number,
        size=size,
    )


def detail(db: Session, session_id: str, outlet_id: str | None) -> SessionHistoryRowOut:
    found = repository.find_with_cashier(db, session_id)
    # Another branch's session answers as missing, so its existence is not revealed.
    if found is None or (outlet_id and found[0].outlet_id != outlet_id):
        raise DomainError(SESSION_NOT_FOUND, status=NOT_FOUND)
    session, username = found
    return row_out(session, username, outlet_name(db, session.outlet_id), totals_of(db, session.id))


def order_detail(db: Session, order_id: str, outlet_id: str | None) -> SessionOrderDetailOut:
    order = db.get(Order, order_id)
    # Another branch's order answers as missing, so its existence is not revealed.
    if order is None or (outlet_id and order.outlet_id != outlet_id):
        raise DomainError(ORDER_NOT_FOUND, status=NOT_FOUND)
    found = repository.find_with_cashier(db, order.cash_session_id)
    base = order_out(order_reading.lines_of(db, [order])[0])
    return SessionOrderDetailOut(**base.model_dump(), cashier_username=found[1] if found else None)


def sold_items(db: Session, session_id: str | None, start: date | None, end: date | None, outlet_id: str | None, number: int, size: int) -> SoldItemPageOut:
    """Menus sold in one session, or in the sessions of a date range when no session is given."""
    if session_id is not None:
        detail(db, session_id, outlet_id)
        scope: tuple = (CashSession.id == session_id,)
    else:
        start, end = month_to_date(start, end)
        scope = sessions_in(start, end, outlet_id)
    found, total, quantity_total, subtotal_total = repository.sold_items_page(db, scope, number, size)
    return SoldItemPageOut(
        start=start,
        end=end,
        items=[SoldItemOut(name=name, qty=qty, subtotal=subtotal) for name, qty, subtotal in found],
        total=total,
        quantity_total=quantity_total,
        subtotal_total=subtotal_total,
        page=number,
        size=size,
    )


def days(db: Session, start: date | None, end: date | None, outlet_id: str | None, number: int, size: int) -> SessionDayPageOut:
    start, end = month_to_date(start, end)
    page_days, total = repository.days_page(db, start, end, outlet_id, number, size)
    sessions = repository.sessions_of_days(db, page_days, outlet_id) if page_days else []
    ids = [session_id for session_id, _, _ in sessions]
    totals = totals_for(db, ids)
    sold = repository.sold_and_voided(db, ids) if ids else {}
    items = []
    for day in page_days:
        of_day = [(session_id, difference) for session_id, session_day, difference in sessions if session_day == day]
        parts = [totals[session_id] for session_id, _ in of_day]
        differences = [difference for _, difference in of_day]
        items.append(
            SessionDayOut(
                day=day,
                sessions=len(of_day),
                transactions=sum(part.transactions for part in parts),
                voided_transactions=sum(part.voided_transactions for part in parts),
                voided_total=sum((sold[session_id][1] for session_id, _ in of_day), Decimal(0)),
                quantity=sum(sold[session_id][0] for session_id, _ in of_day),
                discount_total=sum((sold[session_id][2] for session_id, _ in of_day), Decimal(0)),
                revenue=sum((part.revenue for part in parts), Decimal(0)),
                cash_revenue=sum((part.cash_revenue for part in parts), Decimal(0)),
                non_cash_revenue=sum((part.non_cash_revenue for part in parts), Decimal(0)),
                expenses=sum((part.expenses for part in parts), Decimal(0)),
                difference=None if any(difference is None for difference in differences) else sum(differences, Decimal(0)),
            )
        )
    return SessionDayPageOut(start=start, end=end, items=items, total=total, page=number, size=size)
