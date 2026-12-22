"""Database reads of the low stock report; every aggregate covers all items in one query."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Row, func, select
from sqlalchemy.orm import Session

from app.core.business_days import within
from app.core.clock import today
from app.models.category import Category, Unit
from app.models.ingredient import INGREDIENT_OUT, INGREDIENT_RND, INGREDIENT_WASTE, Ingredient, IngredientCard
from app.core.branches import branch_filter

USAGE_KINDS = (INGREDIENT_OUT, INGREDIENT_WASTE, INGREDIENT_RND)


def active_ingredient_balances(db: Session, outlet_id: str | None) -> list[Row]:
    """(ingredient, category name, unit name, balance) of every active ingredient."""
    return list(
        db.execute(
            select(Ingredient, Category.name, Unit.name, Ingredient.balance)
            .outerjoin(Category, Category.id == Ingredient.category_id)
            .outerjoin(Unit, Unit.id == Ingredient.unit_id)
            .where(Ingredient.is_active.is_(True), *branch_filter(Ingredient.outlet_id, outlet_id))
        ).all()
    )


def usage_window(days: int) -> tuple[date, date]:
    """The last whole business days before today, so a day still running never lowers the pace."""
    current = today()
    return current - timedelta(days=days), current - timedelta(days=1)


def ingredient_usage_in(db: Session, outlet_id: str | None, window: tuple[date, date]) -> dict[str, Decimal]:
    """Positive quantity used, wasted, or spent on R&D on the business days of the window."""
    return dict(
        db.execute(
            select(IngredientCard.ingredient_id, func.coalesce(func.sum(-IngredientCard.qty), 0))
            .where(
                *within(IngredientCard.business_day, *window),
                IngredientCard.kind.in_(USAGE_KINDS),
                *branch_filter(IngredientCard.outlet_id, outlet_id),
            )
            .group_by(IngredientCard.ingredient_id)
        ).all()
    )

