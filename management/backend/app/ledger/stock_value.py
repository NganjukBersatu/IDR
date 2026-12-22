"""Nilai stok bahan dengan rata-rata tertimbang bergerak (keputusan 13), dihitung dari kartu bahan POS per cabang per bahan.

Kartu masuk berharga mengubah harga rata-rata; setiap kartu lain dinilai dengan rata-rata saat itu, sehingga nilai lama tidak ikut
berubah saat harga master bahan diganti. Saat saldo kembali nol, nilainya dinolkan dan sisa pembulatan masuk ke kartu terakhir.
Saat saldo nol atau minus, kartu keluar dinilai dengan harga rata-rata terakhir yang diketahui, sehingga nilai stok ikut minus; barang
masuk yang menutup saldo minus menetapkan harga barunya, dan selisih harga atas bagian yang sudah keluar diakui sebagai penyesuaian.
Perubahan kartu lama menghitung ulang bahan itu dari hari tersebut ke depan, lalu meminta jurnal harian hari-hari itu disusun ulang.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core.money import CENT, ZERO
from app.ledger import recompute

QTY_ZERO = Decimal("0.000")
# Harga rata-rata disimpan enam desimal supaya nilai stok minus tidak bergeser saat dihitung ulang dari hari lain.
UNIT_COST_STEP = Decimal("0.000001")
# Bahan diproses per batch supaya satu putaran tidak menahan usaha lain; kartu satu bahan dibaca per halaman.
REVALUE_BATCH = 50
CARD_PAGE = 2000
RECOMPUTE_BATCH = 1000

PENDING = text("SELECT outlet_id, ingredient_external_id, from_day FROM stock_revaluations WHERE business_id = mgmt_business() ORDER BY requested_at LIMIT :limit")
MARK = text(
    "INSERT INTO stock_revaluations (business_id, outlet_id, ingredient_external_id, from_day) "
    "SELECT mgmt_business(), outlet_id, ingredient, day FROM unnest(CAST(:outlets AS uuid[]), CAST(:ingredients AS text[]), CAST(:days AS date[])) "
    "AS t(outlet_id, ingredient, day) ON CONFLICT (business_id, outlet_id, ingredient_external_id) "
    "DO UPDATE SET from_day = least(stock_revaluations.from_day, excluded.from_day), requested_at = now()"
)
OPENING = text(
    "SELECT closing_qty, closing_value, closing_unit_cost FROM stock_valuations WHERE business_id = mgmt_business() AND outlet_id = :outlet "
    "AND ingredient_external_id = :ingredient AND business_day < :day ORDER BY business_day DESC LIMIT 1"
)
CARDS = text(
    "SELECT id, business_day, created_at, kind, qty, unit_price, first_seen_master_price, expense_external_id, order_external_id, ingredient_name "
    "FROM pos_ingredient_cards "
    "WHERE business_id = mgmt_business() AND outlet_id = :outlet AND ingredient_external_id = :ingredient AND deleted_at IS NULL "
    "AND (business_day, created_at, id) > (CAST(:day AS date), CAST(:created AS timestamptz), CAST(:id AS uuid)) ORDER BY business_day, created_at, id LIMIT :limit"
)
CLEAR = text("DELETE FROM stock_valuations WHERE business_id = mgmt_business() AND outlet_id = :outlet AND ingredient_external_id = :ingredient AND business_day >= :day RETURNING business_day")
INSERT = text(
    "INSERT INTO stock_valuations (business_id, outlet_id, ingredient_external_id, ingredient_name, business_day, closing_qty, closing_value, closing_unit_cost, in_qty, in_value, "
    "unbilled_value, sale_value, usage_value, waste_value, rnd_value, adjustment_value) VALUES (mgmt_business(), :outlet, :ingredient, :name, :day, :closing_qty, "
    ":closing_value, :closing_unit_cost, :in_qty, :in_value, :unbilled_value, :sale_value, :usage_value, :waste_value, :rnd_value, :adjustment_value)"
)
DONE = text("DELETE FROM stock_revaluations WHERE business_id = mgmt_business() AND outlet_id = :outlet AND ingredient_external_id = :ingredient AND from_day = :day")
FIRST_ID = "00000000-0000-0000-0000-000000000000"
FIRST_TIME = "-infinity"


@dataclass
class Day:
    """Pergerakan satu bahan dalam satu hari usaha; nilai keluar positif berarti stok berkurang."""

    name: str
    in_qty: Decimal = QTY_ZERO
    in_value: Decimal = ZERO
    unbilled_value: Decimal = ZERO
    sale_value: Decimal = ZERO
    usage_value: Decimal = ZERO
    waste_value: Decimal = ZERO
    rnd_value: Decimal = ZERO
    adjustment_value: Decimal = ZERO


@dataclass
class Running:
    """Saldo berjalan satu bahan; unit_cost adalah harga rata-rata terakhir yang diketahui, dipakai selama saldo nol atau minus."""

    qty: Decimal
    value: Decimal
    unit_cost: Decimal

    def average(self) -> Decimal:
        return self.value / self.qty if self.qty > 0 else self.unit_cost


def mark(db: Session, items: list[tuple[str, str, date]]) -> None:
    """Menandai (cabang, bahan) yang harus dinilai ulang mulai hari itu; tanda yang ada dipertahankan hari paling awalnya."""
    if items:
        db.execute(MARK, {"outlets": [item[0] for item in items], "ingredients": [item[1] for item in items], "days": [item[2] for item in items]})


def _cards(db: Session, outlet: str, ingredient: str, day: date) -> Iterator[Row[Any]]:
    position: tuple[object, object, str] = (day, FIRST_TIME, FIRST_ID)
    while True:
        rows = db.execute(CARDS, {"outlet": outlet, "ingredient": ingredient, "day": position[0], "created": position[1], "id": position[2], "limit": CARD_PAGE}).all()
        yield from rows
        if len(rows) < CARD_PAGE:
            return
        last = rows[-1]
        position = (last.business_day, last.created_at, str(last.id))


def _apply(state: Running, day: Day, card: Row[Any]) -> None:
    qty = Decimal(card.qty)
    kind = card.kind
    # Barang masuk tanpa harga (tidak lewat pengeluaran) dinilai dengan harga master saat kartunya pertama kali ditarik.
    price = card.unit_price if card.unit_price is not None else card.first_seen_master_price
    if kind == "masuk" and qty > 0 and price is not None:
        value = qty * Decimal(price)
        day.in_qty += qty
        day.in_value += value
        if card.expense_external_id is None:
            day.unbilled_value += value
        was_short = state.qty < 0
        state.qty += qty
        state.value += value
        if was_short:
            # Bagian yang sudah keluar dulu dinilai dengan harga lama; selisihnya terhadap harga barang ini menjadi penyesuaian.
            settled = state.qty * Decimal(price)
            day.adjustment_value += state.value - settled
            state.value = settled
            state.unit_cost = Decimal(price)
        else:
            state.unit_cost = state.average()
        return
    if state.qty <= 0 and state.unit_cost == 0 and price is not None:
        # Bahan yang belum pernah punya harga rata-rata memakai harga master kartunya, supaya kartu keluar pertama tidak bernilai nol.
        state.unit_cost = Decimal(price)
    state.unit_cost = state.average()
    value = -qty * state.unit_cost
    state.qty += qty
    if state.qty == 0:
        # Saldo habis: nilainya nol tepat, dan sisa pembulatan ikut kartu ini supaya tidak ada nilai yatim.
        value = state.value
        state.value = ZERO
    else:
        state.value -= value
    if kind == "keluar":
        if card.order_external_id is not None:
            day.sale_value += value
        else:
            day.usage_value += value
    elif kind == "rusak":
        day.waste_value += value
    elif kind == "rnd":
        day.rnd_value += value
    elif kind == "masuk":
        day.in_qty += qty
        day.in_value -= value
    else:
        day.adjustment_value += value


def revalue(db: Session, outlet: str, ingredient: str, from_day: date) -> set[date]:
    """Menghitung ulang satu bahan dari from_day; mengembalikan hari usaha yang angkanya ditulis ulang."""
    opening = db.execute(OPENING, {"outlet": outlet, "ingredient": ingredient, "day": from_day}).first()
    state = Running(QTY_ZERO, ZERO, ZERO)
    if opening:
        state = Running(Decimal(opening.closing_qty), Decimal(opening.closing_value), Decimal(opening.closing_unit_cost))
    cleared = {row.business_day for row in db.execute(CLEAR, {"outlet": outlet, "ingredient": ingredient, "day": from_day})}
    days: dict[date, Day] = {}
    closings: dict[date, tuple[Decimal, Decimal, Decimal]] = {}
    for card in _cards(db, outlet, ingredient, from_day):
        business_day = card.business_day
        day = days.setdefault(business_day, Day(card.ingredient_name))
        _apply(state, day, card)
        closings[business_day] = (state.qty, state.value, state.unit_cost)
    for business_day, day in days.items():
        closing_qty, closing_value, closing_unit_cost = closings[business_day]
        db.execute(
            INSERT,
            {
                "outlet": outlet,
                "ingredient": ingredient,
                "name": day.name[:255],
                "day": business_day,
                "closing_qty": closing_qty,
                "closing_value": closing_value.quantize(CENT),
                "closing_unit_cost": closing_unit_cost.quantize(UNIT_COST_STEP),
                "in_qty": day.in_qty,
                "in_value": day.in_value.quantize(CENT),
                "unbilled_value": day.unbilled_value.quantize(CENT),
                "sale_value": day.sale_value.quantize(CENT),
                "usage_value": day.usage_value.quantize(CENT),
                "waste_value": day.waste_value.quantize(CENT),
                "rnd_value": day.rnd_value.quantize(CENT),
                "adjustment_value": day.adjustment_value.quantize(CENT),
            },
        )
    # Hari yang dulu bernilai lalu kehilangan semua kartunya juga ikut, supaya jurnalnya dibalik.
    return set(days) | cleared


def process_pending(db: Session, limit: int = REVALUE_BATCH) -> int:
    """Menilai ulang bahan yang ditandai, satu transaksi per bahan, lalu meminta jurnal harian hari-hari yang tersentuh disusun ulang."""
    pending = db.execute(PENDING, {"limit": limit}).all()
    db.commit()
    for row in pending:
        outlet, ingredient, from_day = str(row.outlet_id), row.ingredient_external_id, row.from_day
        touched = revalue(db, outlet, ingredient, from_day)
        days = sorted((outlet, day) for day in touched | {from_day})
        for offset in range(0, len(days), RECOMPUTE_BATCH):
            recompute.request_recompute(db, days[offset : offset + RECOMPUTE_BATCH])
        db.execute(DONE, {"outlet": outlet, "ingredient": ingredient, "day": from_day})
        db.commit()
    return len(pending)
