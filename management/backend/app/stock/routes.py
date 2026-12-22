"""Mutasi stok bahan per periode: jumlah dan nilai rata-rata bergerak (kebutuhan owner #7), dibaca dari stock_valuations."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages, workbook
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.access.scope import report_outlet
from app.core.database import get_db
from app.core.errors import BAD_REQUEST, DomainError
from app.core.money import ZERO, Money

router = APIRouter(prefix="/v1/stock", tags=["stock"])

MAX_RANGE_DAYS = 366
# Satu cabang jarang memakai lebih dari beberapa ratus bahan; batas ini menjaga jawaban tetap terukur.
INGREDIENT_LIMIT = 2000

MUTATIONS = text(
    "WITH opening AS (SELECT DISTINCT ON (outlet_id, ingredient_external_id) outlet_id, ingredient_external_id, ingredient_name, closing_qty, closing_value "
    "FROM stock_valuations WHERE business_id = mgmt_business() AND business_day < :start AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "ORDER BY outlet_id, ingredient_external_id, business_day DESC), "
    "period AS (SELECT outlet_id, ingredient_external_id, max(ingredient_name) AS ingredient_name, sum(in_qty) AS in_qty, sum(in_value) AS in_value, "
    "sum(sale_value) AS sale_value, sum(usage_value) AS usage_value, sum(waste_value) AS waste_value, sum(rnd_value) AS rnd_value, "
    "sum(adjustment_value) AS adjustment_value FROM stock_valuations WHERE business_id = mgmt_business() AND business_day >= :start AND business_day < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) GROUP BY outlet_id, ingredient_external_id), "
    "closing AS (SELECT DISTINCT ON (outlet_id, ingredient_external_id) outlet_id, ingredient_external_id, closing_qty, closing_value "
    "FROM stock_valuations WHERE business_id = mgmt_business() AND business_day < :end AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "ORDER BY outlet_id, ingredient_external_id, business_day DESC) "
    "SELECT c.ingredient_external_id, coalesce(p.ingredient_name, o.ingredient_name) AS ingredient_name, "
    "sum(coalesce(o.closing_qty, 0)) AS opening_qty, sum(coalesce(o.closing_value, 0)) AS opening_value, sum(coalesce(p.in_qty, 0)) AS in_qty, "
    "sum(coalesce(p.in_value, 0)) AS in_value, sum(coalesce(p.sale_value, 0)) AS sale_value, sum(coalesce(p.usage_value, 0)) AS usage_value, "
    "sum(coalesce(p.waste_value, 0)) AS waste_value, sum(coalesce(p.rnd_value, 0)) AS rnd_value, sum(coalesce(p.adjustment_value, 0)) AS adjustment_value, "
    "sum(c.closing_qty) AS closing_qty, sum(c.closing_value) AS closing_value "
    "FROM closing c LEFT JOIN opening o USING (outlet_id, ingredient_external_id) LEFT JOIN period p USING (outlet_id, ingredient_external_id) "
    "GROUP BY c.ingredient_external_id, coalesce(p.ingredient_name, o.ingredient_name) "
    "HAVING sum(c.closing_qty) <> 0 OR sum(coalesce(o.closing_qty, 0)) <> 0 OR sum(coalesce(p.in_qty, 0)) <> 0 OR sum(coalesce(p.sale_value, 0) + coalesce(p.usage_value, 0) "
    "+ coalesce(p.waste_value, 0) + coalesce(p.rnd_value, 0) + coalesce(p.adjustment_value, 0)) <> 0 "
    "ORDER BY 2, 1 LIMIT :limit"
)


class MutationOut(BaseModel):
    ingredient_id: str
    name: str
    opening_qty: str
    opening_value: Money
    in_qty: str
    in_value: Money
    sale_value: Money
    usage_value: Money
    waste_value: Money
    rnd_value: Money
    adjustment_value: Money
    closing_qty: str
    closing_value: Money


class MutationsOut(BaseModel):
    start: date
    end: date
    rows: list[MutationOut]
    total_opening: Money
    total_closing: Money


def _mutations(db: Session, actor: Actor, start: date, end: date, outlet_id: uuid.UUID | None) -> MutationsOut:
    if end <= start or (end - start).days > MAX_RANGE_DAYS:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "RANGE_INVALID", field="end")
    outlet = report_outlet(actor, outlet_id)
    rows = db.execute(MUTATIONS, {"start": start, "end": end, "outlet": outlet, "limit": INGREDIENT_LIMIT}).all()
    shaped = [
        MutationOut(
            ingredient_id=row.ingredient_external_id,
            name=row.ingredient_name,
            opening_qty=f"{row.opening_qty:.3f}",
            opening_value=row.opening_value,
            in_qty=f"{row.in_qty:.3f}",
            in_value=row.in_value,
            sale_value=row.sale_value,
            usage_value=row.usage_value,
            waste_value=row.waste_value,
            rnd_value=row.rnd_value,
            adjustment_value=row.adjustment_value,
            closing_qty=f"{row.closing_qty:.3f}",
            closing_value=row.closing_value,
        )
        for row in rows
    ]
    return MutationsOut(
        start=start,
        end=end,
        rows=shaped,
        total_opening=sum((row.opening_value for row in shaped), ZERO),
        total_closing=sum((row.closing_value for row in shaped), ZERO),
    )


@router.get("/mutations")
def mutations(response: Response, start: date, end: date, outlet_id: uuid.UUID | None = None, actor: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)) -> MutationsOut:
    response.headers["Cache-Control"] = "no-store"
    return _mutations(db, actor, start, end, outlet_id)


EXPORT_HEADER = ("Bahan", "Stok awal", "Nilai awal", "Masuk", "Nilai masuk", "Terjual", "Dipakai", "Rusak", "Uji coba", "Penyesuaian", "Stok akhir", "Nilai akhir")


@router.get("/mutations/export")
def export_mutations(
    start: date, end: date, outlet_id: uuid.UUID | None = None, file_format: workbook.FileFormat = "xlsx", actor: Actor = Depends(requires("ledger.view")), db: Session = Depends(get_db)
) -> Response:
    report = _mutations(db, actor, start, end, outlet_id)
    lines = [
        workbook.Line(
            (
                row.name,
                Decimal(row.opening_qty),
                row.opening_value,
                Decimal(row.in_qty),
                row.in_value,
                row.sale_value,
                row.usage_value,
                row.waste_value,
                row.rnd_value,
                row.adjustment_value,
                Decimal(row.closing_qty),
                row.closing_value,
            )
        )
        for row in report.rows
    ]
    lines.append(workbook.Line(("Total", None, report.total_opening, None, None, None, None, None, None, None, None, report.total_closing), bold=True))
    widths = (36, 12, 18, 12, 18, 18, 18, 18, 18, 18, 12, 18)
    table = workbook.Table("Mutasi Stok", "Mutasi Stok Bahan", workbook.period(start, end), EXPORT_HEADER, lines, widths, frozenset({3, 5, 6, 7, 8, 9, 10, 12}))
    business_name = db.execute(text("SELECT name FROM businesses WHERE id = mgmt_business()")).scalar_one()
    try:
        return workbook.table_file(table, business_name, file_format, f"mutasi-stok-{start:%Y%m%d}-{(end - timedelta(days=1)):%Y%m%d}")
    except workbook.TooManyRows:
        raise DomainError(messages.RANGE_INVALID, BAD_REQUEST, "EXPORT_TOO_LARGE", field="end") from None
