"""Kata yang dikenal pencarian (nama di data dan teks bebas terbaru), disimpan di memori per toko dan disegarkan di latar; kata satu toko tidak pernah dipakai untuk toko lain."""
import logging
import re
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise

from sqlalchemy import select, union_all
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import stores
from app.core.database import SessionLocal
from app.models.cash_session import CashSession
from app.models.category import Category
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.extra import Extra
from app.models.ingredient import CatalogIngredient, Ingredient, IngredientCard
from app.models.leave_request import LeaveRequest
from app.models.menu_item import MenuItem
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.outlet import Outlet
from app.models.outlet_batch import OutletBatch, OutletBatchItem
from app.models.promo import Promo
from app.models.role import Role
from app.models.station import Station
from app.models.task import Task
from app.models.user import User
from app.models.variant import VariantChoice, VariantGroup

NAME_COLUMNS = (
    MenuItem.name, CatalogIngredient.name, Ingredient.name, User.name, User.username, Customer.name, Category.name,
    Outlet.name, Station.name, Extra.name, VariantGroup.name, VariantChoice.name, Promo.name, Role.name,
    OutletBatch.name, OutletBatchItem.label,
)
# Teks yang diketik pengguna, masing-masing hanya baris terbaru supaya biayanya tetap.
RECENT_TEXTS = (
    (Task.title, Task.created_at),
    (Task.description, Task.created_at),
    (Expense.item_name, Expense.created_at),
    (Expense.note, Expense.created_at),
    (IngredientCard.note, IngredientCard.created_at),
    (LeaveRequest.reason, LeaveRequest.created_at),
    (CashSession.note, CashSession.opened_at),
    (Order.customer_name, Order.created_at),
)
RECENT_ROWS = 2_000
# Kata teks bebas baru dikenal bila muncul lebih dari sekali, supaya satu salah ketik di catatan tidak mematikan koreksi.
MIN_TEXT_FREQUENCY = 2
REFRESH_SECONDS = 60
NEVER_LOADED = float("-inf")
# shortcut: kamus dibatasi 50.000 nama, pindahkan koreksi ke database bila jumlah nama mendekati batas ini.
MAX_NAMES = 50_000
WORD = re.compile(r"[^\W_]+")

log = logging.getLogger("cafe.search")


@dataclass(frozen=True)
class Terms:
    words: tuple[str, ...] = ()
    frequency: Counter[str] = field(default_factory=Counter)
    joined: dict[str, tuple[str, ...]] = field(default_factory=dict)


@dataclass
class _Door:
    terms: Terms = field(default_factory=Terms)
    loaded_at: float = NEVER_LOADED
    loading: threading.Lock = field(default_factory=threading.Lock)


# shortcut: satu kamus di memori per toko tanpa batas jumlah toko, ganti ke cache bersama bila toko aktif mencapai ribuan.
_doors: dict[str, _Door] = {}
_doors_lock = threading.Lock()


def _door_of(store_id: str) -> _Door:
    with _doors_lock:
        return _doors.setdefault(store_id, _Door())


def current() -> Terms:
    """Kamus toko yang sedang dilayani, kosong di luar permintaan toko; tidak pernah menunggu database: data basi dipakai dulu sementara penyegaran berjalan di latar."""
    store_id = stores.current()
    if store_id is None:
        return Terms()
    door = _door_of(store_id)
    if door.loaded_at == NEVER_LOADED:
        # Pencarian pertama toko ini di proses ini belum punya kamus lama untuk dipakai, jadi dimuat sekali di tempat.
        refresh(store_id)
    elif time.monotonic() - door.loaded_at >= REFRESH_SECONDS and not door.loading.locked():
        threading.Thread(target=refresh, args=(store_id,), name="search-terms", daemon=True).start()
    return door.terms


def refresh(store_id: str) -> None:
    door = _door_of(store_id)
    with door.loading:
        if door.loaded_at != NEVER_LOADED and time.monotonic() - door.loaded_at < REFRESH_SECONDS:
            return
        door.loaded_at = time.monotonic()
        try:
            with stores.using(store_id), SessionLocal() as db:
                names, texts = _names(db), _texts(db)
        except SQLAlchemyError:
            log.warning("search terms not refreshed, the previous ones stay in use", exc_info=True)
            return
        door.terms = _terms(names, texts)


def _names(db: Session) -> list[str]:
    names = union_all(*(select(column.label("name")) for column in NAME_COLUMNS)).subquery()
    return list(db.scalars(select(names.c.name).where(names.c.name.is_not(None)).limit(MAX_NAMES)))


def _texts(db: Session) -> list[str]:
    found: list[str] = []
    for column, newest in RECENT_TEXTS:
        found += db.scalars(select(column).where(column.is_not(None)).order_by(newest.desc()).limit(RECENT_ROWS))
    recent_orders = select(Order.id).order_by(Order.created_at.desc()).limit(RECENT_ROWS)
    found += db.scalars(select(OrderItem.note).where(OrderItem.order_id.in_(recent_orders), OrderItem.note.is_not(None)))
    return found


def _terms(names: list[str], texts: list[str]) -> Terms:
    frequency: Counter[str] = Counter()
    joined: dict[str, tuple[str, ...]] = {}
    in_texts: Counter[str] = Counter()
    for name in names:
        words = WORD.findall(name.lower())
        frequency.update(words)
        joined.update({first + second: (first, second) for first, second in pairwise(words)})
    for text in texts:
        in_texts.update(WORD.findall(text.lower()))
    frequency.update({word: count for word, count in in_texts.items() if word in frequency or count >= MIN_TEXT_FREQUENCY})
    return Terms(tuple(frequency), frequency, joined)
