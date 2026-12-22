from typing import Literal

from pydantic import BaseModel, Field


class DemoStatusOut(BaseModel):
    # False when the switch is turned off on this server or there is no demo snapshot; the sign-in page then hides the button.
    available: bool
    active: bool
    stage: Literal["idle", "preparing", "loading", "linking", "ready", "failed"]
    percent: int
    error_code: str | None


class DemoDeviceIn(BaseModel):
    """Identitas perangkat yang masuk demo operasional, sama dengan saat memasang perangkat sungguhan."""

    android_id: str | None = Field(None, max_length=64)
    serial: str | None = Field(None, max_length=80)
    brand: str | None = Field(None, max_length=60)
    model: str | None = Field(None, max_length=80)


class DemoOperationalOut(BaseModel):
    id: str
    outlet_id: str
    name: str
    section: str
    # Token perangkat dan token kasir yang memegangnya, seperti hasil memasang perangkat lalu memindai QR.
    token: str
    user_name: str
    user_token: str
