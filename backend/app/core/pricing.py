# Satu pintu harga menu per cabang (belum termasuk pajak dan layanan) beserta persentasenya.
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import ZERO, decimal_of, round_price
from app.models.cafe_settings import CafeSettings
from app.models.menu_item import MenuItem, MenuOutletPrice

PERCENT = 100


def rates_of(menu: MenuItem, settings: CafeSettings | None) -> tuple[Decimal, Decimal]:
    # Cabang tanpa baris pengaturan berarti pajak dan layanan 0%; persentase milik menu mengalahkan milik cabang.
    default_tax = decimal_of(settings.tax_percent) if settings else ZERO
    default_service = decimal_of(settings.service_percent) if settings else ZERO
    tax = decimal_of(menu.tax_percent) if menu.tax_percent is not None else default_tax
    service = decimal_of(menu.service_percent) if menu.service_percent is not None else default_service
    return tax, service


def rates(db: Session, outlet_id: str, menu: MenuItem) -> tuple[Decimal, Decimal]:
    """Persentase pajak dan layanan yang ditambahkan di atas harga menu itu di cabang itu."""
    return rates_of(menu, db.get(CafeSettings, outlet_id))


def price_map_many(db: Session, outlet_ids: list[str], menus: list[MenuItem]) -> dict[tuple[str, str], Decimal]:
    # Satu query berapa pun jumlah cabangnya.
    base = {(outlet_id, menu.id): decimal_of(menu.price) for outlet_id in outlet_ids for menu in menus}
    if base:
        rows = db.execute(
            select(MenuOutletPrice.outlet_id, MenuOutletPrice.menu_item_id, MenuOutletPrice.price).where(
                MenuOutletPrice.outlet_id.in_(outlet_ids), MenuOutletPrice.menu_item_id.in_([menu.id for menu in menus])
            )
        ).all()
        for outlet_id, menu_id, price in rows:
            base[(outlet_id, menu_id)] = Decimal(str(price))
    return {key: round_price(price) for key, price in base.items()}


def price_map(db: Session, outlet_id: str | None, menus: list[MenuItem]) -> dict[str, Decimal]:
    # Tanpa cabang, harga dasar dikembalikan apa adanya.
    result = {menu.id: decimal_of(menu.price) for menu in menus}
    if not outlet_id or not menus:
        return result
    rows = db.execute(
        select(MenuOutletPrice.menu_item_id, MenuOutletPrice.price).where(
            MenuOutletPrice.outlet_id == outlet_id,
            MenuOutletPrice.menu_item_id.in_(list(result)),
        )
    ).all()
    for menu_id, price in rows:
        result[menu_id] = Decimal(str(price))
    return {menu_id: round_price(price) for menu_id, price in result.items()}
