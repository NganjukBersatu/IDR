from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.finance import cash_count
from app.core.finance.session_rows import SessionHistoryRowOut
from app.models.cash_session import CashSessionStatus

MAX_NOTE_LENGTH = 500


class SessionOpenIn(BaseModel):
    opening_cash: Decimal = Field(ge=0)


class CashCountLine(BaseModel):
    """Jumlah lembar atau keping satu pecahan; `kind` membedakan Rp1.000 kertas dari Rp1.000 logam."""

    kind: str = Field(pattern="^(note|coin)$")
    denomination: int = Field(gt=0)
    quantity: int = Field(ge=0, le=cash_count.MAX_QUANTITY)
    remark: str | None = Field(None, max_length=cash_count.MAX_REMARK_LENGTH)


class SessionCloseIn(BaseModel):
    """`actual_cash` for an ordinary session; the three parts when the session holds a shopping fund."""

    actual_cash: Decimal | None = Field(None, ge=0)
    actual_float: Decimal | None = Field(None, ge=0)
    actual_shopping: Decimal | None = Field(None, ge=0)
    actual_revenue: Decimal | None = Field(None, ge=0)
    note: str | None = Field(None, max_length=MAX_NOTE_LENGTH)
    # Hanya dikirim tablet toko yang memakai fitur hitung uang; totalnya harus sama dengan uang yang dihitung.
    cash_count: list[CashCountLine] | None = Field(None, max_length=len(cash_count.DENOMINATIONS))


class SessionOut(BaseModel):
    id: str
    opened_at: datetime
    # The day every sale, expense, promo and receipt number of this session belongs to.
    business_day: date
    opening_cash: Decimal
    shift_code: str | None
    # Decided when the session opened: closing then asks for float, shopping fund and revenue separately.
    three_parts: bool
    planned_float: Decimal | None
    planned_shopping: Decimal | None


class RecapOut(BaseModel):
    session: SessionOut
    status: CashSessionStatus
    revenue: Decimal
    cash_revenue: Decimal
    non_cash_revenue: Decimal
    drawer_expenses: Decimal
    other_fund_expenses: Decimal
    shopping_fund_used: Decimal
    transactions: int
    voided_transactions: int
    expected_cash: Decimal
    # Three-part sessions only: cash sales less drawer and shopping-fund purchases.
    expected_revenue: Decimal
    actual_cash: Decimal | None
    difference: Decimal | None
    actual_float: Decimal | None
    actual_shopping: Decimal | None
    actual_revenue: Decimal | None
    note: str | None
    # Orders of this session still at a station; closing anyway takes them off the board.
    station_open_orders: int = 0
    # Toko ini memakai borang hitung uang per pecahan saat tutup sesi; mati bagi toko lain.
    cash_count_enabled: bool = False
    cash_count: list[CashCountLine] = []


class MethodTotalOut(BaseModel):
    label: str
    cash: bool
    amount: Decimal
    transactions: int


class OwnSessionPageOut(BaseModel):
    items: list[SessionHistoryRowOut]
    total: int
    page: int
    size: int


class CashierSoldItemOut(BaseModel):
    name: str
    qty: int
    subtotal: Decimal


class CashierSoldItemPageOut(BaseModel):
    items: list[CashierSoldItemOut]
    total: int
    page: int
    size: int
