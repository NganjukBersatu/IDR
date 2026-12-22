from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from web.management.cafe_settings import constants as c

# Kode yang sama dengan app.core.orders.order_types; pesanan baru di kasir mulai dari jenis ini.
OrderType = Literal["free_table", "take_away"]

class WifiEntry(BaseModel):
    area: str = Field(min_length=1, max_length=c.MAX_WIFI_TEXT)
    ssid: str = Field(min_length=1, max_length=c.MAX_WIFI_TEXT)


class SocialEntry(BaseModel):
    icon: str = Field(min_length=1, max_length=c.MAX_SOCIAL_TEXT, description="Tabler icon class, e.g. ti-brand-instagram")
    handle: str = Field(min_length=1, max_length=c.MAX_SOCIAL_TEXT)


class CafeSettingsIn(BaseModel):
    """A field left out stays as it was; an explicit null clears only the target margin."""

    name: str | None = Field(None, min_length=1, max_length=c.MAX_NAME)
    address: str | None = Field(None, max_length=c.MAX_ADDRESS)
    phone: str | None = Field(None, max_length=c.MAX_PHONE)
    complaint_number: str | None = Field(None, max_length=c.MAX_PHONE)
    wifi: list[WifiEntry] | None = Field(None, max_length=c.MAX_WIFI_ENTRIES)
    wifi_password: str | None = Field(None, max_length=c.MAX_WIFI_PASSWORD)
    social: list[SocialEntry] | None = Field(None, max_length=c.MAX_SOCIAL_ENTRIES)
    receipt_greeting: str | None = Field(None, max_length=c.MAX_GREETING)
    cost_markup_percent: Decimal | None = Field(None, ge=0, le=c.MAX_MARKUP_PERCENT)
    target_margin_percent: Decimal | None = Field(None, gt=0, lt=c.MAX_PERCENT)
    tax_percent: Decimal | None = Field(None, ge=0, le=c.MAX_PERCENT)
    service_percent: Decimal | None = Field(None, ge=0, le=c.MAX_PERCENT)
    default_order_type: OrderType | None = None


class CafeSettingsOut(BaseModel):
    outlet_id: str
    exists: bool = Field(description="False while the branch has no settings row yet")
    name: str
    address: str
    phone: str
    complaint_number: str
    wifi: list[WifiEntry]
    wifi_password: str
    social: list[SocialEntry]
    receipt_greeting: str
    cost_markup_percent: Decimal
    target_margin_percent: Decimal | None
    tax_percent: Decimal
    service_percent: Decimal
    default_order_type: OrderType = Field(description="The order type a new order on the cashier starts with")
    has_receipt_logo: bool = Field(description="False while the branch prints the built-in logo of the tablet app")
    receipt_logo_version: int = Field(description="Rises with every logo change; also tells the web a new picture to load")
