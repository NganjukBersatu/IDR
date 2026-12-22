"""Bentuk jawaban laporan keuangan: Laba Rugi, Posisi Keuangan, dan Arus Kas."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.core.money import Money


class AccountAmount(BaseModel):
    account_id: str
    code: str
    name: str
    # Bertanda menurut sisi normal bagiannya: pendapatan dan liabilitas positif di kredit, aset dan beban positif di debit.
    amount: Money


class Section(BaseModel):
    rows: list[AccountAmount]
    total: Money


class ProfitAndLoss(BaseModel):
    start: date
    end: date
    revenue: Section
    cost_of_sales: Section
    gross_profit: Money
    operating_expenses: Section
    operating_profit: Money
    other_income: Section
    other_expenses: Section
    net_profit: Money


class FinancialPosition(BaseModel):
    # Saldo pada akhir hari ini.
    on: date
    assets: Section
    liabilities: Section
    equity: Section
    # Laba bersih sejak awal pembukuan sampai tanggal ini; belum ada tutup buku tahunan, jadi ditampilkan sebagai bagian ekuitas.
    accumulated_profit: Money
    # Modal ditambah laba yang belum dibagi.
    total_equity: Money
    total_liabilities_and_equity: Money
    # Barang yang sudah diterima tetapi tagihannya belum dicatat; pengingat untuk owner.
    goods_received_unbilled: Money
    balanced: bool


FlowSection = Literal["operating", "investing", "financing", "opening"]


class FlowRow(BaseModel):
    # Akun lawan kas: dari mana uang masuk atau untuk apa uang keluar.
    account_id: str
    code: str
    name: str
    inflow: Money
    outflow: Money
    net: Money


class FlowGroup(BaseModel):
    section: FlowSection
    rows: list[FlowRow]
    net: Money


class CashFlow(BaseModel):
    start: date
    end: date
    opening_cash: Money
    groups: list[FlowGroup]
    net_change: Money
    closing_cash: Money


class EquityRow(BaseModel):
    account_id: str
    code: str
    name: str
    # Bertanda di sisi kredit: setoran menambah, prive mengurangi.
    opening: Money
    change: Money
    closing: Money


class EquityChanges(BaseModel):
    start: date
    end: date
    rows: list[EquityRow]
    # Laba yang belum ditutup ke Laba Ditahan: saldo sebelum start, laba bersih dalam rentang, dan saldo akhirnya.
    profit_opening: Money
    net_profit: Money
    profit_closing: Money
    total_opening: Money
    total_change: Money
    total_closing: Money


class ExpenseRow(BaseModel):
    account_id: str
    code: str
    name: str
    amount: Money
    # Periode sebelumnya yang sama panjang, tepat sebelum start.
    previous_amount: Money
    # Persen dari total beban dan dari penjualan; kosong bila pembaginya nol.
    share_percent: Decimal | None
    sales_percent: Decimal | None


class ExpenseDetail(BaseModel):
    memo: str
    amount: Money
    entries: int


class OperatingExpenses(BaseModel):
    start: date
    end: date
    previous_start: date
    rows: list[ExpenseRow]
    total: Money
    previous_total: Money
    sales: Money
    sales_percent: Decimal | None
    # Rincian per keterangan akun Beban Operasional Lain (paling besar dulu, maksimal 50).
    other_details: list[ExpenseDetail]
