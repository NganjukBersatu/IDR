"""Database reads for the sessions of the person holding the tablet."""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.finance.session_totals import VALID_ORDER
from app.models.cash_session import CashSession
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.user import User


def own_page(db: Session, user_id: str, start: date | None, end: date | None, page: int, size: int, sort: str | None = None) -> tuple[list[tuple[CashSession, str]], int]:
    """Newest first; a missing bound leaves that side open."""
    filters = [CashSession.cashier_id == user_id]
    if start is not None:
        filters.append(CashSession.business_day >= start)
    if end is not None:
        filters.append(CashSession.business_day <= end)
    total = db.scalar(select(func.count()).select_from(CashSession).where(*filters)) or 0
    rows = db.execute(
        select(CashSession, User.username)
        .join(User, User.id == CashSession.cashier_id)
        .where(*filters)
        .order_by(CashSession.opened_at.asc() if sort == "time" else CashSession.opened_at.desc(), CashSession.id)
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    return [(session, username) for session, username in rows], total


def sold_items_page(db: Session, session_id: str, page: int, size: int) -> tuple[list[tuple[str, int, Decimal]], int]:
    """Items of one session grouped by menu name, most sold first; voided orders are left out like the session revenue."""
    grouped = (
        select(OrderItem.menu_item_name.label("name"), func.sum(OrderItem.qty).label("qty"), func.sum(OrderItem.subtotal).label("subtotal"))
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.cash_session_id == session_id, VALID_ORDER)
        .group_by(OrderItem.menu_item_name)
        .subquery()
    )
    total = db.scalar(select(func.count()).select_from(grouped)) or 0
    rows = db.execute(select(grouped.c.name, grouped.c.qty, grouped.c.subtotal).order_by(grouped.c.qty.desc(), grouped.c.name).offset((page - 1) * size).limit(size)).all()
    return [(name, int(qty), Decimal(subtotal)) for name, qty, subtotal in rows], total
