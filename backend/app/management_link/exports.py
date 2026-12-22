"""Data satu toko yang dibaca layanan Management secara berkala, per aliran dan per rentang hari usaha.

Setiap aliran mengembalikan baris apa adanya dalam rentang [from, until) dan berhalaman lewat ID (keyset), sehingga penarik bisa
mengulang rentang yang sama dan mendapat jawaban yang sama. Angka harian memakai filter dan rumus laporan Laba Rugi web admin
(valid_orders_in, ingredient_cards_in, dan seterusnya), supaya angka Management selalu sama dengan angka web admin.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, case, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.core.business_days import (
    expenses_in,
    ingredient_cards_in,
    overpayments_in,
    sessions_in,
    valid_orders_in,
)
from app.core.clock import local_date, now, today
from app.employee.attendance.summary import repository as schedule_repository
from app.employee.attendance.summary.service import absence_starts, lateness_of, unrecorded_absences
from app.models.attendance import Attendance as AttendanceRecord
from app.models.attendance import AttendanceStatus
from app.models.cash_session import CashSession, CashSessionStatus
from app.models.category import Category
from app.models.day_off import DayOff
from app.models.deposit import Deposit, DepositDay
from app.models.expense import Expense
from app.models.ingredient import (
    INGREDIENT_IN,
    INGREDIENT_RND,
    INGREDIENT_WASTE,
    Ingredient,
    IngredientCard,
    IngredientCount,
    IngredientCountLine,
)
from app.models.leave_request import LeaveRequest
from app.models.menu_item import MenuItem
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.outlet import Outlet
from app.models.overpayment import Overpayment
from app.models.overtime import Overtime as OvertimeRecord
from app.models.payment_method import PaymentMethod
from app.management_link.entry import PERMISSION_ENTER
from app.models.role import Role
from app.models.schedule import Schedule
from app.models.user import User

MAX_RANGE_DAYS = 31
PAGE_LIMIT = 1000
CENT = Decimal("0.01")
NO_METHOD = ""

# Nama aliran yang boleh diminta; kunci sama dengan nama stream di sisi Management.
STREAMS = frozenset({"bounds", "outlets", "users", "payment_methods", "expenses", "attendance", "overtime", "leaves", "day_offs", "ingredient_cards", "daily", "category_daily"})
RANGED = frozenset({"expenses", "attendance", "overtime", "leaves", "day_offs", "ingredient_cards", "daily", "category_daily"})


@dataclass(frozen=True)
class Page:
    rows: list[dict[str, object]]
    next_after: str | None


def _paged(db: Session, query: Select, id_column, after: str | None, shape) -> Page:
    if after is not None:
        query = query.where(id_column > after)
    rows = db.execute(query.order_by(id_column).limit(PAGE_LIMIT + 1)).all()
    more = len(rows) > PAGE_LIMIT
    rows = rows[:PAGE_LIMIT]
    return Page([shape(row) for row in rows], str(rows[-1][0]) if more and rows else None)


def _iso(value: datetime | date | None) -> str | None:
    return value.isoformat() if value is not None else None


def _money(value: object) -> str:
    return f"{Decimal(str(value or 0)).quantize(CENT):.2f}"


def bounds(db: Session) -> Page:
    """Hari usaha pertama yang punya penjualan atau pengeluaran; penarik memulai riwayat dari sini, bukan dari tanggal tebakan."""
    first_order = select(func.min(Order.business_day)).scalar_subquery()
    first_expense = select(func.min(Expense.business_day)).scalar_subquery()
    first = db.execute(select(func.least(first_order, first_expense))).scalar()
    return Page([{"first_day": _iso(first)}], None)


def outlets(db: Session, after: str | None) -> Page:
    query = select(Outlet.id, Outlet.name, Outlet.is_active)
    return _paged(db, query, Outlet.id, after, lambda row: {"id": row.id, "name": row.name, "active": bool(row.is_active)})


def users(db: Session, after: str | None) -> Page:
    """Hanya yang dibutuhkan penggajian dan pencatatan: tanpa kontak, alamat, atau data pribadi lain."""
    # Tanda izin masuk ikut dikirim supaya Management menampilkan siapa yang menunggu diberi peran.
    query = select(User.id, User.name, User.username, User.outlet_id, User.is_active, User.joined_date, Role).outerjoin(Role, Role.id == User.role_id)
    return _paged(
        db,
        query,
        User.id,
        after,
        lambda row: {
            "id": row.id,
            "name": row.name or row.username,
            "outlet_id": row.outlet_id,
            "active": bool(row.is_active),
            "joined_on": _iso(row.joined_date),
            "management_access": row.Role is not None and row.Role.allows(PERMISSION_ENTER),
        },
    )


def payment_methods(db: Session, after: str | None) -> Page:
    query = select(PaymentMethod.id, PaymentMethod.outlet_id, PaymentMethod.code, PaymentMethod.label, PaymentMethod.fee_percent, PaymentMethod.is_active)
    return _paged(
        db,
        query,
        PaymentMethod.id,
        after,
        lambda row: {"id": row.id, "outlet_id": row.outlet_id, "code": row.code, "label": row.label, "fee_percent": f"{Decimal(str(row.fee_percent or 0)):.3f}", "active": bool(row.is_active)},
    )


def expenses(db: Session, start: date, end: date, after: str | None) -> Page:
    """Pembelian bahan dikenali dari bahan yang dipilih di pengeluaran itu sendiri (Expense.ingredient_id).

    Kartu bahan tidak dipakai sebagai penanda: kolom IngredientCard.expense_id tidak pernah diisi oleh pencatatan mana pun di template ini.
    """
    query = select(
        Expense.id, Expense.outlet_id, Expense.business_day, Expense.created_at, Expense.item_name, Expense.amount, Expense.fund_source, Expense.ingredient_id, Expense.routine_item_id
    ).where(*expenses_in(start, end, None))
    return _paged(
        db,
        query,
        Expense.id,
        after,
        lambda row: {
            "id": row.id,
            "outlet_id": row.outlet_id,
            "business_day": _iso(row.business_day),
            "spent_at": _iso(row.created_at),
            "item_name": row.item_name,
            "amount": _money(row.amount),
            "fund_source": str(row.fund_source.value if hasattr(row.fund_source, "value") else row.fund_source),
            "ingredient_id": row.ingredient_id,
            "routine_item_id": row.routine_item_id,
        },
    )


SCHEDULE_ABSENCE_PREFIX = "schedule:"


def _attendance_row(record: AttendanceRecord, late_minutes: int, late_penalty: int) -> dict[str, object]:
    return {
        "id": record.id,
        "outlet_id": record.outlet_id,
        "user_id": record.user_id,
        "work_date": _iso(record.date),
        "status": str(record.status.value),
        "shift_code_id": record.shift_code_id,
        "schedule_id": record.schedule_id,
        "clock_in_at": _iso(record.clock_in_at),
        "clock_out_at": _iso(record.clock_out_at),
        "late_minutes": late_minutes,
        "late_penalty": _money(late_penalty),
    }


def _schedule_absence_row(schedule: Schedule) -> dict[str, object]:
    return {
        "id": f"{SCHEDULE_ABSENCE_PREFIX}{schedule.id}",
        "outlet_id": schedule.outlet_id,
        "user_id": schedule.user_id,
        "work_date": _iso(schedule.date),
        "status": AttendanceStatus.ABSENT.value,
        "shift_code_id": schedule.shift_code_id,
        "schedule_id": schedule.id,
        "clock_in_at": None,
        "clock_out_at": None,
        "late_minutes": 0,
        "late_penalty": _money(0),
    }


def attendance(db: Session, start: date, end: date, after: str | None) -> Page:
    """Kehadiran beserta menit terlambat dan dendanya menurut setelan cabang; halaman terakhir menyertakan tidak masuk yang disimpulkan dari jadwal."""
    query = select(AttendanceRecord).where(AttendanceRecord.date >= start, AttendanceRecord.date <= end)
    if after is not None:
        query = query.where(AttendanceRecord.id > after)
    records = list(db.scalars(query.order_by(AttendanceRecord.id).limit(PAGE_LIMIT + 1)).all())
    more = len(records) > PAGE_LIMIT
    records = records[:PAGE_LIMIT]
    lateness = lateness_of(db, records)
    rows = [_attendance_row(record, *lateness[record.id]) for record in records]
    if more:
        return Page(rows, records[-1].id)
    rows.extend(_schedule_absence_row(schedule) for schedule in unrecorded_absences(db, start, end, today()))
    return Page(rows, None)


def overtime(db: Session, start: date, end: date, after: str | None) -> Page:
    query = select(OvertimeRecord.id, OvertimeRecord.outlet_id, OvertimeRecord.user_id, OvertimeRecord.date, OvertimeRecord.start_at, OvertimeRecord.end_at).where(
        OvertimeRecord.date >= start, OvertimeRecord.date <= end
    )
    return _paged(
        db,
        query,
        OvertimeRecord.id,
        after,
        lambda row: {"id": row.id, "outlet_id": row.outlet_id, "user_id": row.user_id, "work_date": _iso(row.date), "start_at": _iso(row.start_at), "end_at": _iso(row.end_at)},
    )


def leaves(db: Session, start: date, end: date, after: str | None) -> Page:
    """Izin yang menyentuh rentang itu, termasuk yang mulai sebelum atau berakhir sesudahnya."""
    query = select(LeaveRequest.id, LeaveRequest.user_id, LeaveRequest.type, LeaveRequest.status, LeaveRequest.start_date, LeaveRequest.end_date).where(
        LeaveRequest.start_date <= end, LeaveRequest.end_date >= start
    )
    return _paged(
        db,
        query,
        LeaveRequest.id,
        after,
        lambda row: {
            "id": row.id,
            "user_id": row.user_id,
            "kind": str(row.type.value if hasattr(row.type, "value") else row.type),
            "status": str(row.status.value if hasattr(row.status, "value") else row.status),
            "start_on": _iso(row.start_date),
            "end_on": _iso(row.end_date),
        },
    )


def day_offs(db: Session, start: date, end: date, after: str | None) -> Page:
    query = select(DayOff.id, DayOff.outlet_id, DayOff.user_id, DayOff.date).where(DayOff.date >= start, DayOff.date <= end)
    return _paged(db, query, DayOff.id, after, lambda row: {"id": row.id, "outlet_id": row.outlet_id, "user_id": row.user_id, "day_off_on": _iso(row.date)})


# Alpa malam bisa berlaku sampai sehari sesudah tanggal jadwalnya, jadi jadwal dua hari sebelum pengecekan terakhir ikut dibaca.
ABSENCE_LOOKBACK_DAYS = 2


@dataclass(frozen=True)
class AbsenceTimes:
    checked_at: datetime
    # Hari yang alpanya mulai berlaku sesudah pengecekan sebelumnya, sampai checked_at.
    due_days: list[date]
    # Saat alpa berikutnya mulai berlaku; kosong bila tidak ada jadwal yang menunggu.
    next_at: datetime | None


def absence_times(db: Session, after: datetime) -> AbsenceTimes:
    """Alpa otomatis tidak ditulis ke mana pun saat berlaku, jadi Management menanyakan kapan alpa berlaku untuk menarik hari itu tepat waktu."""
    checked_at = now()
    current_day = today()
    starts = absence_starts(db, local_date(after) - timedelta(days=ABSENCE_LOOKBACK_DAYS), current_day + timedelta(days=1))
    due_days = sorted({day for day, starts_at in starts if after < starts_at <= checked_at})
    upcoming = [starts_at for _, starts_at in starts if starts_at > checked_at]
    if not upcoming:
        later = schedule_repository.first_schedule_day_after(db, current_day + timedelta(days=1))
        upcoming = [starts_at for _, starts_at in absence_starts(db, later, later)] if later else []
    return AbsenceTimes(checked_at, due_days, min(upcoming) if upcoming else None)


def ingredient_cards(db: Session, start: date, end: date, after: str | None) -> Page:
    """Setiap pergerakan bahan: bahan penilaian rata-rata bergerak di Management (masuk berharga, keluar, rusak, uji coba, penyesuaian)."""
    query = select(
        IngredientCard.id,
        IngredientCard.outlet_id,
        IngredientCard.ingredient_id,
        IngredientCard.ingredient_name,
        IngredientCard.kind,
        IngredientCard.qty,
        IngredientCard.unit_price,
        IngredientCard.expense_id,
        IngredientCard.order_id,
        IngredientCard.created_at,
        IngredientCard.business_day,
        Ingredient.unit_price.label("master_price"),
    ).join(Ingredient, Ingredient.id == IngredientCard.ingredient_id).where(*ingredient_cards_in(start, end, None), IngredientCard.ingredient_id.is_not(None))
    return _paged(
        db,
        query,
        IngredientCard.id,
        after,
        lambda row: {
            "id": row.id,
            "outlet_id": row.outlet_id,
            "ingredient_id": row.ingredient_id,
            "ingredient_name": row.ingredient_name,
            "kind": row.kind,
            "qty": f"{Decimal(str(row.qty)):.3f}",
            "unit_price": _money(row.unit_price) if row.unit_price is not None else None,
            "expense_id": row.expense_id,
            "order_id": row.order_id,
            "created_at": _iso(row.created_at),
            "business_day": _iso(row.business_day),
            # Harga master saat ini; Management menyimpannya sekali saat kartu pertama masuk, untuk barang masuk tanpa harga.
            "master_price": _money(row.master_price) if row.master_price is not None else None,
        },
    )


def _figure(name: str, outlet, day, ref, amount) -> Select:
    return select(literal(name).label("figure"), outlet.label("outlet_id"), day.label("business_day"), ref.label("ref"), amount.label("amount"))


def _charged_on_top():
    """Pajak atau layanan ditambahkan di atas harga menu; pesanan sebelum itu memuatnya di dalam harga dan jumlahnya nol."""
    return Order.tax_amount + Order.service_amount > 0


def daily(db: Session, start: date, end: date) -> list[dict[str, object]]:
    """Angka per cabang per hari usaha: penjualan per metode bayar, pajak dan biaya layanan yang dipungut, HPP, susut, uji coba, selisih hitung, kelebihan bayar,
    selisih kas, setoran, dan barang masuk tanpa pengeluaran. Satu query gabungan; jumlah baris kecil (hari × cabang × jenis)."""
    no_ref = literal(NO_METHOD)
    # Pesanan lama yang hanya menyimpan kode metode dikenali dari kodenya, supaya penjualan yang sudah dibayar tidak terbaca sebagai piutang.
    by_code = select(func.min(PaymentMethod.id)).where(PaymentMethod.outlet_id == Order.outlet_id, PaymentMethod.code == Order.payment_method).correlate(Order).scalar_subquery()
    method = func.coalesce(Order.payment_method_id, by_code, no_ref)
    sales = _figure("sale", Order.outlet_id, Order.business_day, method, func.sum(Order.total)).where(*valid_orders_in(start, end, None)).group_by(
        Order.outlet_id, Order.business_day, method
    )
    cost = (
        _figure("cogs", Order.outlet_id, Order.business_day, no_ref, func.sum(case((OrderItem.unit_cost.is_not(None), OrderItem.unit_cost * OrderItem.qty), else_=0)))
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .where(*valid_orders_in(start, end, None))
        .group_by(Order.outlet_id, Order.business_day)
    )
    # Pesanan yang menyimpan jumlah pajak memakai angka itu; pesanan lama menghitungnya dari bagian harga menu (ekstra tidak dikenai),
    # dikurangi diskon secara proporsional; baris lama tanpa persentase dianggap tanpa pajak dan layanan.
    snapshotted = OrderItem.tax_percent.is_not(None)
    gross = OrderItem.unit_price * OrderItem.qty / (literal(100) + OrderItem.tax_percent + func.coalesce(OrderItem.service_percent, 0))
    lines = (
        select(
            OrderItem.order_id.label("order_id"),
            func.sum(case((snapshotted, gross * OrderItem.tax_percent), else_=0)).label("tax_gross"),
            func.sum(case((snapshotted, gross * func.coalesce(OrderItem.service_percent, 0)), else_=0)).label("service_gross"),
            func.sum(OrderItem.subtotal).label("subtotal"),
        )
        # Tanpa saringan ini seluruh item pesanan toko dijumlahkan di setiap permintaan.
        .where(OrderItem.order_id.in_(select(Order.id).where(*valid_orders_in(start, end, None))))
        .group_by(OrderItem.order_id)
        .subquery()
    )
    paid_share = func.greatest(lines.c.subtotal - Order.discount, 0) / func.nullif(lines.c.subtotal, 0)

    def collected(name: str, stored, gross_column) -> Select:
        return (
            _figure(name, Order.outlet_id, Order.business_day, no_ref, func.sum(case((_charged_on_top(), stored), else_=gross_column * paid_share)))
            .select_from(Order)
            .join(lines, lines.c.order_id == Order.id)
            .where(*valid_orders_in(start, end, None))
            .group_by(Order.outlet_id, Order.business_day)
        )

    taxed = collected("sale_tax", Order.tax_amount, lines.c.tax_gross)
    serviced = collected("sale_service", Order.service_amount, lines.c.service_gross)
    losses = (
        _figure(
            "loss",
            IngredientCard.outlet_id,
            IngredientCard.business_day,
            IngredientCard.kind,
            func.sum(-IngredientCard.qty * Ingredient.unit_price),
        )
        .select_from(IngredientCard)
        .join(Ingredient, Ingredient.id == IngredientCard.ingredient_id)
        .where(*ingredient_cards_in(start, end, None), IngredientCard.kind.in_([INGREDIENT_WASTE, INGREDIENT_RND]))
        .group_by(IngredientCard.outlet_id, IngredientCard.business_day, IngredientCard.kind)
    )
    unbilled = (
        _figure(
            "received_unbilled",
            IngredientCard.outlet_id,
            IngredientCard.business_day,
            no_ref,
            func.sum(IngredientCard.qty * func.coalesce(IngredientCard.unit_price, Ingredient.unit_price)),
        )
        .select_from(IngredientCard)
        .join(Ingredient, Ingredient.id == IngredientCard.ingredient_id)
        .where(*ingredient_cards_in(start, end, None), IngredientCard.kind == INGREDIENT_IN, IngredientCard.expense_id.is_(None))
        .group_by(IngredientCard.outlet_id, IngredientCard.business_day)
    )
    counted = (
        _figure(
            "count_difference",
            IngredientCount.outlet_id,
            IngredientCount.period_end,
            no_ref,
            func.sum((IngredientCountLine.book_balance - IngredientCountLine.counted) * IngredientCountLine.value),
        )
        .select_from(IngredientCountLine)
        .join(IngredientCount, IngredientCount.id == IngredientCountLine.count_id)
        .where(IngredientCount.period_end >= start, IngredientCount.period_end <= end)
        .group_by(IngredientCount.outlet_id, IngredientCount.period_end)
    )
    overpaid = _figure("overpayment", Overpayment.outlet_id, Overpayment.business_day, no_ref, func.sum(Overpayment.amount)).where(*overpayments_in(start, end, None)).group_by(
        Overpayment.outlet_id, Overpayment.business_day
    )
    drawer = (
        _figure("cash_difference", CashSession.outlet_id, CashSession.business_day, no_ref, func.sum(CashSession.difference))
        .where(*sessions_in(start, end, None), CashSession.status == CashSessionStatus.CLOSED, CashSession.difference.is_not(None))
        .group_by(CashSession.outlet_id, CashSession.business_day)
    )
    deposited = (
        _figure("deposit", Deposit.outlet_id, DepositDay.day, no_ref, func.sum(DepositDay.amount))
        .select_from(DepositDay)
        .join(Deposit, Deposit.id == DepositDay.deposit_id)
        .where(DepositDay.day >= start, DepositDay.day <= end)
        .group_by(Deposit.outlet_id, DepositDay.day)
    )
    combined = union_all(sales, taxed, serviced, cost, losses, unbilled, counted, overpaid, drawer, deposited)
    return [
        {"figure": row.figure, "outlet_id": row.outlet_id, "business_day": _iso(row.business_day), "ref": row.ref or NO_METHOD, "amount": _money(row.amount)}
        for row in db.execute(combined)
        if Decimal(str(row.amount or 0)).quantize(CENT) != 0
    ]


def category_daily(db: Session, start: date, end: date) -> list[dict[str, object]]:
    """Penjualan dan modal per cabang per hari per kategori menu: penjualan tanpa pajak dan layanan, setelah diskon dialokasikan
    proporsional; modal dari harga pokok yang dibekukan saat jual. Kategori diambil dari menu saat ini (baris tidak menyimpannya)."""
    snapshotted = OrderItem.tax_percent.is_not(None)
    collected = OrderItem.unit_price * OrderItem.qty * (OrderItem.tax_percent + func.coalesce(OrderItem.service_percent, 0)) / (
        literal(100) + OrderItem.tax_percent + func.coalesce(OrderItem.service_percent, 0)
    )
    order_subtotal = func.sum(OrderItem.subtotal).over(partition_by=OrderItem.order_id)
    lines = (
        select(
            Order.outlet_id.label("outlet_id"),
            Order.business_day.label("business_day"),
            func.coalesce(MenuItem.category_id, literal(NO_METHOD)).label("category_id"),
            OrderItem.qty.label("qty"),
            ((OrderItem.subtotal - case((snapshotted & ~_charged_on_top(), collected), else_=0)) * func.greatest(order_subtotal - Order.discount, 0) / func.nullif(order_subtotal, 0)).label("sales"),
            (func.coalesce(OrderItem.unit_cost, 0) * OrderItem.qty).label("cost"),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .outerjoin(MenuItem, MenuItem.id == OrderItem.menu_item_id)
        .where(*valid_orders_in(start, end, None))
        .subquery()
    )
    query = (
        select(lines.c.outlet_id, lines.c.business_day, lines.c.category_id, Category.name, func.sum(lines.c.qty).label("qty"), func.sum(lines.c.sales).label("sales"), func.sum(lines.c.cost).label("cost"))
        .outerjoin(Category, Category.id == lines.c.category_id)
        .group_by(lines.c.outlet_id, lines.c.business_day, lines.c.category_id, Category.name)
        .order_by(lines.c.outlet_id, lines.c.business_day, lines.c.category_id)
    )
    return [
        {
            "outlet_id": row.outlet_id,
            "business_day": _iso(row.business_day),
            "category_id": row.category_id,
            "category_name": row.name,
            "qty": int(row.qty or 0),
            "sales": _money(row.sales),
            "cost": _money(row.cost),
        }
        for row in db.execute(query)
    ]


def range_end(until: date) -> date:
    """Hari terakhir yang ikut (until tidak termasuk)."""
    return until - timedelta(days=1)

