"""Laba kotor per kategori menu dari ringkasan harian kasir, ditambah rasio kinerja dari Laba Rugi.

Penjualan per kategori tanpa pajak dan layanan (setelah diskon) dan modal yang dibekukan kasir saat menjual, jadi angkanya perkiraan
dan bisa berbeda dari Laba Rugi bila ada penjualan di luar menu. Menu tanpa kategori atau yang sudah dihapus dikelompokkan sendiri.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.money import ZERO, Money, money
from app.financial_statements import service

HUNDRED = Decimal(100)
CATEGORIES = text(
    "SELECT category_external_id, max(category_name) AS name, sum(qty) AS qty, sum(sales) AS sales, sum(cost) AS cost FROM pos_category_daily "
    "WHERE business_id = mgmt_business() AND business_day >= :start AND business_day < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) GROUP BY category_external_id ORDER BY sum(sales) DESC, category_external_id LIMIT 500"
)
# Satu baris lebih banyak dari batas supaya rentang yang terlalu besar ketahuan tanpa menghitung total.
MAX_DAILY_ROWS = 10000
DAILY = text(
    "SELECT business_day, category_external_id, max(category_name) AS name, sum(qty) AS qty, sum(sales) AS sales FROM pos_category_daily "
    "WHERE business_id = mgmt_business() AND business_day >= :start AND business_day < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) GROUP BY business_day, category_external_id "
    "ORDER BY business_day, category_external_id LIMIT :limit"
)


class TooManyRows(Exception):
    """Rentang memuat lebih banyak baris harian daripada batas laporan."""


class DailyCategorySale(BaseModel):
    day: date
    category_id: str
    # Kosong untuk menu tanpa kategori atau yang sudah dihapus.
    name: str | None
    qty: int
    sales: Money


class CategorySales(BaseModel):
    start: date
    end: date
    rows: list[DailyCategorySale]


class CategoryRow(BaseModel):
    category_id: str
    # Kosong untuk menu tanpa kategori atau yang sudah dihapus.
    name: str | None
    qty: int
    sales: Money
    cost: Money
    gross_profit: Money
    # Kosong bila penjualannya nol.
    margin_percent: Decimal | None
    share_percent: Decimal | None


class Ratios(BaseModel):
    gross_margin_percent: Decimal | None
    net_margin_percent: Decimal | None
    cost_of_sales_percent: Decimal | None
    expense_percent: Decimal | None


class CategoryProfit(BaseModel):
    start: date
    end: date
    rows: list[CategoryRow]
    total_sales: Money
    total_cost: Money
    ratios: Ratios


def _percent(part: Decimal, whole: Decimal) -> Decimal | None:
    return None if whole == ZERO else money(part * HUNDRED / whole)


def category_profit(db: Session, *, start: date, end: date, outlet_id: str | None) -> CategoryProfit:
    found = db.execute(CATEGORIES, {"start": start, "end": end, "outlet": outlet_id}).all()
    total_sales = sum((row.sales for row in found), ZERO)
    rows = [
        CategoryRow(
            category_id=row.category_external_id,
            name=row.name,
            qty=row.qty,
            sales=row.sales,
            cost=row.cost,
            gross_profit=row.sales - row.cost,
            margin_percent=_percent(row.sales - row.cost, row.sales),
            share_percent=_percent(row.sales, total_sales),
        )
        for row in found
    ]
    report = service.profit_and_loss(db, start=start, end=end, outlet_id=outlet_id)
    revenue = report.revenue.total
    ratios = Ratios(
        gross_margin_percent=_percent(report.gross_profit, revenue),
        net_margin_percent=_percent(report.net_profit, revenue),
        cost_of_sales_percent=_percent(report.cost_of_sales.total, revenue),
        expense_percent=_percent(report.operating_expenses.total, revenue),
    )
    return CategoryProfit(start=start, end=end, rows=rows, total_sales=total_sales, total_cost=sum((row.cost for row in found), ZERO), ratios=ratios)


def category_sales(db: Session, *, start: date, end: date, outlet_id: str | None) -> CategorySales:
    """Penjualan per kategori menu per hari usaha, urut tanggal."""
    found = db.execute(DAILY, {"start": start, "end": end, "outlet": outlet_id, "limit": MAX_DAILY_ROWS + 1}).all()
    if len(found) > MAX_DAILY_ROWS:
        raise TooManyRows
    rows = [DailyCategorySale(day=row.business_day, category_id=row.category_external_id, name=row.name, qty=row.qty, sales=row.sales) for row in found]
    return CategorySales(start=start, end=end, rows=rows)
