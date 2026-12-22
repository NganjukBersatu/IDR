"""Satu pintu cetak Mode Kasir: empat slot per tablet dan pemetaan kategori Bar dan Dapur per cabang, berdiri sendiri dari stasiun Mode Stasiun."""
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.catalog.menu import CATEGORY_KIND
from app.core.errors import DomainError
from app.models.category import Category
from app.models.cashier_print import CATEGORY_SLOTS, CashierOutletSlot, CashierPrintCategory, CashierPrintSlot, CashierSlot
from app.models.device import Device
from app.models.printer_category import DevicePrinter, DeviceSlot, PrinterConnection
from app.models.station import StationKind

NOT_FOUND = 404
CATEGORY_NOT_FOUND = "Kategori menu tidak ditemukan. Muat ulang halaman, lalu pilih lagi."
CATEGORY_TWICE = "Satu kategori hanya bisa masuk ke Bar atau Dapur, tidak keduanya."
SLOT_NAMES = {CashierSlot.BAR: "Bar", CashierSlot.KITCHEN: "Dapur", CashierSlot.WAITER: "Waiter"}
SLOT_KINDS = {CashierSlot.BAR: StationKind.MAKE, CashierSlot.KITCHEN: StationKind.MAKE, CashierSlot.WAITER: StationKind.DELIVER}
SLOT_ORDER = (CashierSlot.RECEIPT, CashierSlot.BAR, CashierSlot.KITCHEN, CashierSlot.WAITER)


def slots_of(db: Session, device_ids: list[str]) -> dict[str, dict[CashierSlot, CashierPrintSlot]]:
    """Slot tersimpan tiap tablet Mode Kasir; tablet yang belum punya baris tidak ada di hasil."""
    if not device_ids:
        return {}
    found: dict[str, dict[CashierSlot, CashierPrintSlot]] = {}
    for row in db.scalars(select(CashierPrintSlot).where(CashierPrintSlot.device_id.in_(device_ids))).all():
        found.setdefault(row.device_id, {})[CashierSlot(row.slot)] = row
    return found


OUTLET_SLOTS = (CashierSlot.BAR, CashierSlot.KITCHEN, CashierSlot.WAITER)


def outlet_slot_ids(db: Session, outlet_id: str) -> dict[CashierSlot, str]:
    """ID slot Bar, Dapur, dan Waiter di cabang ini, dibuat bila belum ada; sama untuk semua tablet Mode Kasir cabang itu."""
    db.execute(
        insert(CashierOutletSlot).values([{"outlet_id": outlet_id, "slot": slot.value} for slot in OUTLET_SLOTS]).on_conflict_do_nothing(index_elements=["outlet_id", "slot"])
    )
    rows = db.execute(select(CashierOutletSlot.slot, CashierOutletSlot.id).where(CashierOutletSlot.outlet_id == outlet_id)).all()
    return {CashierSlot(slot): slot_id for slot, slot_id in rows}


def ensure_slots(db: Session, device: Device) -> dict[CashierSlot, CashierPrintSlot]:
    """Melengkapi empat slot tablet Mode Kasir: bawaannya Struk, Bar, dan Dapur aktif, Waiter mati, semuanya tanpa pemotong."""
    have = slots_of(db, [device.id]).get(device.id, {})
    ids = outlet_slot_ids(db, device.outlet_id)
    for slot in SLOT_ORDER:
        if slot not in have:
            row = CashierPrintSlot(device_id=device.id, slot=slot.value, enabled=slot != CashierSlot.WAITER, has_cutter=False)
            if slot in ids:
                row.ref_id = ids[slot]
            db.add(row)
            have[slot] = row
    db.flush()
    return have


def save_slots(db: Session, device: Device, values: dict[str, dict[str, bool]]) -> None:
    """Menyimpan aktif dan pemotong tiap slot yang dikirim; slot yang tidak dikirim tetap seperti semula."""
    have = ensure_slots(db, device)
    for slot, setting in values.items():
        if setting is None:
            continue
        row = have[CashierSlot(slot)]
        if setting.get("enabled") is not None:
            row.enabled = bool(setting["enabled"])
        if setting.get("has_cutter") is not None:
            row.has_cutter = bool(setting["has_cutter"])
    db.flush()


def categories_of(db: Session, outlet_id: str) -> dict[CashierSlot, list[str]]:
    """Kategori menu tiap slot Bar dan Dapur di cabang ini, urut nama kategori."""
    found: dict[CashierSlot, list[str]] = {slot: [] for slot in CATEGORY_SLOTS}
    rows = db.execute(
        select(CashierPrintCategory.category_id, CashierOutletSlot.slot)
        .join(CashierOutletSlot, (CashierOutletSlot.outlet_id == CashierPrintCategory.outlet_id) & (CashierOutletSlot.id == CashierPrintCategory.slot_id))
        .join(Category, Category.id == CashierPrintCategory.category_id)
        .where(CashierPrintCategory.outlet_id == outlet_id)
        .order_by(Category.name, Category.id)
    ).all()
    for category_id, slot in rows:
        found[CashierSlot(slot)].append(category_id)
    return found


def save_categories(db: Session, outlet_id: str, bar: list[str], kitchen: list[str]) -> None:
    """Mengganti seluruh pemetaan Bar dan Dapur di cabang ini; kategori ganda atau tidak dikenal ditolak."""
    wanted = {CashierSlot.BAR: set(bar), CashierSlot.KITCHEN: set(kitchen)}
    if wanted[CashierSlot.BAR] & wanted[CashierSlot.KITCHEN]:
        raise DomainError(CATEGORY_TWICE)
    every = wanted[CashierSlot.BAR] | wanted[CashierSlot.KITCHEN]
    if every:
        known = set(db.scalars(select(Category.id).where(Category.id.in_(every), Category.kind == CATEGORY_KIND)).all())
        if known != every:
            raise DomainError(CATEGORY_NOT_FOUND, status=NOT_FOUND)
    db.execute(delete(CashierPrintCategory).where(CashierPrintCategory.outlet_id == outlet_id, CashierPrintCategory.category_id.not_in(every)))
    slot_ids = outlet_slot_ids(db, outlet_id)
    rows = [{"outlet_id": outlet_id, "category_id": category_id, "slot_id": slot_ids[slot]} for slot, ids in wanted.items() for category_id in sorted(ids)]
    if rows:
        statement = insert(CashierPrintCategory).values(rows)
        db.execute(statement.on_conflict_do_update(index_elements=["outlet_id", "category_id"], set_={"slot_id": statement.excluded.slot_id}))
    db.flush()


def printer_states(db: Session, slots: dict[str, dict[CashierSlot, CashierPrintSlot]]) -> dict[str, dict[CashierSlot, tuple[str, str | None]]]:
    """Keadaan printer tiap slot aktif dari laporan tablet: slot Kasir dari laporan struk, slot lain dari laporan dengan ID slotnya."""
    if not slots:
        return {}
    reports: dict[str, list[DevicePrinter]] = {}
    for row in db.scalars(select(DevicePrinter).where(DevicePrinter.device_id.in_(list(slots)))).all():
        reports.setdefault(row.device_id, []).append(row)
    found: dict[str, dict[CashierSlot, tuple[str, str | None]]] = {}
    for device_id, by_slot in slots.items():
        states: dict[CashierSlot, tuple[str, str | None]] = {}
        for slot, row in by_slot.items():
            if not row.enabled:
                continue
            report = next(
                (item for item in reports.get(device_id, []) if (item.printer_slot == DeviceSlot.RECEIPT if slot == CashierSlot.RECEIPT else item.station_id == row.ref_id)),
                None,
            )
            if report is None:
                states[slot] = ("printer_missing", None)
            else:
                states[slot] = ("ready" if report.connection == PrinterConnection.CONNECTED else "printer_disconnected", report.printer_name)
        found[device_id] = states
    return found
