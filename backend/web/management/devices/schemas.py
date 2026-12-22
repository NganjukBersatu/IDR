from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.devices.device_layout import DeviceLayout
from app.core.devices.device_stations import MAX_STATIONS
from app.models.station import StationKind
from web.management.devices.constants import MAX_NAME_LENGTH

DeviceMode = Literal["cashier", "station"]


class CashierSlotIn(BaseModel):
    """Satu slot cetak Mode Kasir; yang tidak dikirim tetap seperti semula."""

    enabled: bool | None = None
    has_cutter: bool | None = None


class CashierPrintsIn(BaseModel):
    receipt: CashierSlotIn | None = None
    bar: CashierSlotIn | None = None
    kitchen: CashierSlotIn | None = None
    waiter: CashierSlotIn | None = None


class CashierSlotOut(BaseModel):
    enabled: bool
    has_cutter: bool
    # Keadaan printer slot aktif dari laporan tablet: ready, printer_missing, atau printer_disconnected; kosong bila slot nonaktif.
    printer_state: str | None = None
    printer_name: str | None = None


class CashierPrintsOut(BaseModel):
    receipt: CashierSlotOut
    bar: CashierSlotOut
    kitchen: CashierSlotOut
    waiter: CashierSlotOut


class CashierCategoriesIn(BaseModel):
    bar: list[str] = Field(default_factory=list, max_length=500)
    kitchen: list[str] = Field(default_factory=list, max_length=500)


class CashierCategoriesOut(BaseModel):
    bar: list[str]
    kitchen: list[str]


class DeviceCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    # Dengan mode: semua stasiun yang dicentang, dan server menurunkan yang dipegang serta yang dicetak dari tablet ini.
    # Tanpa mode (klien lama): stasiun yang dipegang tablet ini.
    station_ids: list[str] = Field(default_factory=list, max_length=MAX_STATIONS)
    # Klien lama saja: stasiun tanpa tablet yang struknya dikirim dari tablet ini; diabaikan bila mode dikirim.
    print_station_ids: list[str] = Field(default_factory=list, max_length=MAX_STATIONS)
    mode: DeviceMode | None = None
    layout: DeviceLayout = "auto"
    # Hanya Mode Kasir: slot cetak sendiri; stasiun tidak dipakai.
    cashier_prints: CashierPrintsIn | None = None


class DeviceUpdateIn(BaseModel):
    """A field left out stays as it was."""

    name: str | None = Field(None, min_length=1, max_length=MAX_NAME_LENGTH)
    station_ids: list[str] | None = Field(None, max_length=MAX_STATIONS)
    print_station_ids: list[str] | None = Field(None, max_length=MAX_STATIONS)
    mode: DeviceMode | None = None
    # Mengganti tampilan tidak memasang ulang perangkat; app membacanya dari jawaban berikutnya.
    layout: DeviceLayout | None = None
    cashier_prints: CashierPrintsIn | None = None


class StationOptionOut(BaseModel):
    id: str
    name: str
    kind: StationKind
    # Tablet terdaftar di cabang yang memegang stasiun ini; kosong berarti stasiun ini belum aktif di cabang itu.
    device_names: list[str]
    # Semua tablet cabang ini (terdaftar atau menunggu) yang memegang stasiun ini, dan yang mencetaknya dari kasir (Mode Kasir).
    holder_device_ids: list[str]
    printer_device_ids: list[str]


class DeviceOut(BaseModel):
    id: str
    outlet_id: str
    outlet_name: str
    name: str
    section: str
    status: str
    mode: DeviceMode
    layout: DeviceLayout
    android_id: str | None
    serial: str | None
    brand: str | None
    model: str | None
    # Nama admin yang menambahkan perangkat; kosong bila akunnya sudah tidak ada.
    registered_by_name: str | None
    # Kapan data cabang yang dibaca perangkat (menu, harga cabang, promo, metode bayar) terakhir berubah.
    data_changed_at: datetime | None
    # Kosong bila perangkat belum pernah dipakai; selain itu apakah perangkat tersambung sejak perubahan terakhir.
    has_latest_data: bool | None
    created_at: datetime
    paired_at: datetime | None
    last_used_at: datetime | None
    station_ids: list[str]
    station_names: list[str]
    print_station_ids: list[str]
    print_station_names: list[str]
    # Terisi hanya untuk Mode Kasir.
    cashier_prints: CashierPrintsOut | None = None


class DeviceDetailOut(DeviceOut):
    """Only the detail page receives the pairing code; the device list never carries it."""

    # Empty for a device whose code was issued before codes were kept; the admin issues a new code.
    pairing_code: str | None


class DeviceCodeOut(DeviceOut):
    code: str = Field(description="The pairing code; it stays valid for pairing the device again until a new code is issued")
