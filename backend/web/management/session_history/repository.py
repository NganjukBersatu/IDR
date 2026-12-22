"""Database reads for the cash session history."""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.business_days import branch_filter, sessions_in
from app.core.finance.session_totals import VALID_ORDER, expenses_column, revenue_column
from app.core.search import across
from app.core.sorting import SqlSorting
from app.models.cash_session import CashSession, CashSessionStatus
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.outlet import Outlet
from app.models.user import User

SORTING = SqlSorting(
    columns={
        "cashier": User.username,
        "outlet": select(Outlet.name).where(Outlet.id == CashSession.outlet_id).scalar_subquery(),
        "opened_at": CashSession.opened_at,
        "closed_at": CashSession.closed_at,
        "revenue": revenue_column(CashSession.id),
        "expenses": expenses_column(CashSession.id),
        "difference": CashSession.difference,
    },
    default=(CashSession.opened_at.desc(),),
    tiebreak=CashSession.id,
)


def page_of(
    db: Session,
    start: date,
    end: date,
    outlet_id: str | None,
    running: bool | None,
    search: str | None,
    sort: str | None,
    page: int,
    size: int,
) -> tuple[list[tuple[CashSession, str]], int]:
    filters = [
        *sessions_in(start, end, outlet_id),
    ]
    if running is not None:
        filters.append(CashSession.status == (CashSessionStatus.OPEN if running else CashSessionStatus.CLOSED))
    if search:
        filters.append(across(search, lambda has: or_(has(User.username), has(User.name), has(CashSession.shift_code), has(CashSession.note))))
    joined = select(CashSession, User.username).join(User, User.id == CashSession.cashier_id).where(*filters)
    total = db.scalar(select(func.count()).select_from(joined.subquery())) or 0
    rows = db.execute(joined.order_by(*SORTING.order_by(sort)).offset((page - 1) * size).limit(size)).all()
    return [(session, username) for session, username in rows], total


def find_with_cashier(db: Session, session_id: str) -> tuple[CashSession, str] | None:
    row = db.execute(
        select(CashSession, User.username).join(User, User.id == CashSession.cashier_id).where(CashSession.id == session_id)
    ).first()
    return (row[0], row[1]) if row else None


def sold_items_page(db: Session, scope: tuple, page: int, size: int) -> tuple[list[tuple[str, int, Decimal]], int, int, Decimal]:
    """Menus sold under `scope` (a session or the sessions of a date range), most sold first, with the totals over all pages; voided orders are left out."""
    grouped = (
        select(OrderItem.menu_item_name.label("name"), func.sum(OrderItem.qty).label("qty"), func.sum(OrderItem.subtotal).label("subtotal"))
        .join(Order, Order.id == OrderItem.order_id)
        .join(CashSession, CashSession.id == Order.cash_session_id)
        .where(VALID_ORDER, *scope)
        .group_by(OrderItem.menu_item_name)
        .subquery()
    )
    total, qty_total, subtotal_total = db.execute(select(func.count(), func.coalesce(func.sum(grouped.c.qty), 0), func.coalesce(func.sum(grouped.c.subtotal), 0)).select_from(grouped)).one()
    rows = db.execute(select(grouped.c.name, grouped.c.qty, grouped.c.subtotal).order_by(grouped.c.qty.desc(), grouped.c.name).offset((page - 1) * size).limit(size)).all()
    return [(name, int(qty), Decimal(subtotal)) for name, qty, subtotal in rows], int(total), int(qty_total), Decimal(subtotal_total)


def days_page(db: Session, start: date, end: date, outlet_id: str | None, page: int, size: int) -> tuple[list[date], int]:
    """The business days that have sessions, newest first."""
    days = select(CashSession.business_day.label("day")).where(*sessions_in(start, end, outlet_id)).group_by(CashSession.business_day).subquery()
    total = db.scalar(select(func.count()).select_from(days)) or 0
    rows = db.scalars(select(days.c.day).order_by(days.c.day.desc()).offset((page - 1) * size).limit(size)).all()
    return list(rows), total


def sessions_of_days(db: Session, days: list[date], outlet_id: str | None) -> list[tuple[str, date, Decimal | None]]:
    """Id, business day, and difference of every session on those days."""
    rows = db.execute(select(CashSession.id, CashSession.business_day, CashSession.difference).where(CashSession.business_day.in_(days), *branch_filter(CashSession.outlet_id, outlet_id))).all()
    return [(session_id, day, None if difference is None else Decimal(difference)) for session_id, day, difference in rows]


def sold_and_voided(db: Session, session_ids: list[str]) -> dict[str, tuple[int, Decimal, Decimal]]:
    """Items sold, the money of voided orders, and the promo discount of valid orders per session; voided orders are not part of the items."""
    items = db.execute(
        select(Order.cash_session_id, func.sum(OrderItem.qty)).join(OrderItem, OrderItem.order_id == Order.id).where(Order.cash_session_id.in_(session_ids), VALID_ORDER).group_by(Order.cash_session_id)
    ).all()
    voided = db.execute(select(Order.cash_session_id, func.sum(Order.total)).where(Order.cash_session_id.in_(session_ids), Order.voided_at.is_not(None)).group_by(Order.cash_session_id)).all()
    discounts = db.execute(select(Order.cash_session_id, func.sum(Order.discount)).where(Order.cash_session_id.in_(session_ids), VALID_ORDER).group_by(Order.cash_session_id)).all()
    quantities = {session_id: int(qty or 0) for session_id, qty in items}
    promos = {session_id: Decimal(total or 0) for session_id, total in discounts}
    refunds = {session_id: Decimal(total or 0) for session_id, total in voided}
    return {session_id: (quantities.get(session_id, 0), refunds.get(session_id, Decimal(0)), promos.get(session_id, Decimal(0))) for session_id in session_ids}
