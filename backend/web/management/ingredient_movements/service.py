"""Receiving ingredients and correcting the ledger; the balance of an ingredient is always the sum of its rows."""
from sqlalchemy.orm import Session

from datetime import date
from decimal import Decimal

from app.core.ingredients import ledger, openings
from app.models.ingredient import IngredientCard
from app.models.user import User
from app.core.uploads import UploadedFile


def receive(db: Session, user: User, outlet_id: str, ingredient_id: str, qty: Decimal, unit_price: Decimal | None, note: str | None, received_on: date | None) -> IngredientCard:
    if received_on is not None:
        openings.check_received_on(db, outlet_id, received_on)
    return ledger.receive(db, user, outlet_id, ingredient_id, qty, unit_price, note, received_on)


def update(db: Session, user: User, card_id: str, values: dict) -> IngredientCard:
    card = ledger.own_card(db, user.locked_outlet_id, card_id)
    moved = values.get("received_on")
    if moved is not None and moved != card.business_day:
        openings.check_received_on(db, card.outlet_id, moved)
    return ledger.correct(db, user.locked_outlet_id, card_id, values)


def delete(db: Session, user: User, card_id: str) -> None:
    ledger.remove(db, user.locked_outlet_id, card_id)


def set_proof(db: Session, user: User, card_id: str, image: UploadedFile) -> IngredientCard:
    return ledger.set_proof(db, user.locked_outlet_id, card_id, image)


def read(db: Session, user: User, card_id: str) -> IngredientCard:
    """One card for its page; a card of another branch answers as missing."""
    return ledger.own_card(db, user.locked_outlet_id, card_id)

