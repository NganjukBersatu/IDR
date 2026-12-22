"""Sinkronisasi satu toko tertaut: setup awal lewat tombol Sinkronkan (referensi dan seluruh riwayat bertahap), sesudahnya follow()
menarik tepat hari usaha yang tercatat berubah di kasir (catatan perubahan kasir, dibaca app.pos_sync.follower setiap kali kasir meng-commit).

Panggilan ke POS selalu di luar transaksi (aturan 4.10.1): satu rentang ditarik utuh ke memori, baru ditulis dalam satu transaksi.
Riwayat dimulai dari hari usaha pertama toko (aliran bounds), maju paling banyak beberapa rentang per panggilan supaya satu
permintaan tetap singkat.
"""

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import live
from app.core.clock import today
from app.ledger import recompute, stock_value
from app.opening_balances.service import follow_cashier_start
from app.payables.payments import sync_expense_settlement
from app.pos_sync import mirror
from app.pos_sync.client import Change, PosExportClient, PosSyncError, Row

log = logging.getLogger("management.pos_sync")

CHUNK_DAYS = 31
BACKFILL_CHUNKS_PER_RUN = 3
RECOMPUTE_BATCH = 1000
HISTORY_STREAM = "history"
# Ditulis saat setup awal selesai: sejak itu toko diikuti dari catatan perubahan kasir.
FOLLOWING_STREAM = "following"
ABSENCES_STREAM = "absences"
RANGED_PEOPLE = ("attendance", "overtime", "leaves", "day_offs")
RANGED_STREAMS = ("expenses", *RANGED_PEOPLE, "ingredient_cards", "daily", "category_daily")
# Sumber catatan perubahan kasir (template/backend/alembic/versions/m3b5d7f9e24c_management_changes.py) dan aliran ekspor yang membacanya;
# sumber tanpa aliran hanya data referensi (cabang, pengguna, peran, metode bayar), yang ditarik ulang di setiap follow().
SOURCE_STREAMS: dict[str, tuple[str, ...]] = {
    "expenses": ("expenses",),
    "ingredient_cards": ("ingredient_cards", "daily"),
    "ingredients": ("ingredient_cards", "daily"),
    "orders": ("daily", "category_daily"),
    "order_items": ("daily", "category_daily"),
    "cash_sessions": ("daily",),
    "deposits": ("daily",),
    "deposit_days": ("daily",),
    "overpayments": ("daily",),
    "ingredient_counts": ("daily",),
    "ingredient_count_lines": ("daily",),
    "payment_method_codes": ("daily",),
    "categories": ("category_daily",),
    "menu_items": ("category_daily",),
    "attendance_records": ("attendance",),
    "schedules": ("attendance",),
    "shift_codes": ("attendance",),
    "cafe_settings": ("attendance",),
    "overtime_records": ("overtime",),
    "leave_requests": ("leaves",),
    "day_offs": ("day_offs",),
    "users": (),
    "roles": (),
    "outlets": (),
    "payment_methods": (),
}

STATE = text("SELECT synced_through FROM pos_sync_states WHERE store_link_id = :link AND stream = :stream")
SUCCEEDED = text(
    "INSERT INTO pos_sync_states (store_link_id, business_id, stream, synced_through, last_success_at, consecutive_failures) "
    "VALUES (:link, mgmt_business(), :stream, :through, now(), 0) ON CONFLICT (store_link_id, stream) DO UPDATE SET "
    "synced_through = greatest(pos_sync_states.synced_through, excluded.synced_through), last_success_at = now(), consecutive_failures = 0, last_failure_code = NULL"
)
FAILED = text(
    "INSERT INTO pos_sync_states (store_link_id, business_id, stream, last_failure_at, last_failure_code, consecutive_failures) "
    "VALUES (:link, mgmt_business(), :stream, now(), :code, 1) ON CONFLICT (store_link_id, stream) DO UPDATE SET "
    "last_failure_at = now(), last_failure_code = excluded.last_failure_code, consecutive_failures = pos_sync_states.consecutive_failures + 1"
)
# Jam pengecekan alpa terakhir menurut jam kasir, disimpan di baris status aliran "absences".
ABSENCES_CHECKED = text(
    "INSERT INTO pos_sync_states (store_link_id, business_id, stream, last_success_at, consecutive_failures) "
    "VALUES (:link, mgmt_business(), :stream, :checked_at, 0) ON CONFLICT (store_link_id, stream) DO UPDATE SET "
    "last_success_at = greatest(pos_sync_states.last_success_at, excluded.last_success_at), consecutive_failures = 0, last_failure_code = NULL"
)
LAST_CHECK = text("SELECT last_success_at FROM pos_sync_states WHERE store_link_id = :link AND stream = :stream")
TIME_ZONE = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
BOOKS_START_ON = text("SELECT books_start_on FROM businesses WHERE id = mgmt_business()")
BOOKS_START = text("UPDATE businesses SET books_start_on = least(coalesce(books_start_on, :first), :first) WHERE id = mgmt_business()")


@dataclass(frozen=True)
class Link:
    id: str
    business_id: str
    store: str


@dataclass(frozen=True)
class Window:
    start: date
    until: date
    # Hanya rentang riwayat setup yang memajukan posisi riwayat; tarikan hari yang berubah tidak.
    advances_history: bool = False


def _windows(start: date, until: date, *, history: bool) -> list[Window]:
    windows: list[Window] = []
    cursor = start
    while cursor < until:
        end = min(cursor + timedelta(days=CHUNK_DAYS), until)
        windows.append(Window(cursor, end, history))
        cursor = end
    return windows


def _tomorrow(db: Session) -> date:
    zone = db.execute(TIME_ZONE).scalar_one()
    db.commit()
    return today(zone) + timedelta(days=1)


def _first_day(client: PosExportClient, link: Link) -> date | None:
    """Hari usaha pertama toko di kasir; kosong bila toko belum punya transaksi."""
    empty: Row = {}
    first = next(iter(client.rows(link.store, "bounds")), empty).get("first_day")
    return date.fromisoformat(first) if first else None


def _plan(db: Session, client: PosExportClient, link: Link) -> tuple[list[Window], bool]:
    """Rentang riwayat yang ditarik panggilan ini dan apakah riwayat sudah sampai hari ini."""
    tomorrow = _tomorrow(db)
    through = db.execute(STATE, {"link": link.id, "stream": HISTORY_STREAM}).scalar()
    books_start = db.execute(BOOKS_START_ON).scalar()
    db.commit()
    if through is None or books_start is None:
        start = _first_day(client, link) or tomorrow - timedelta(days=1)
        db.execute(BOOKS_START, {"first": start})
        # Saldo awal yang sudah diisi owner ikut pindah ke sehari sebelum tanggal mulai yang baru.
        follow_cashier_start(db)
        db.commit()
        through = start if through is None else through
    history = _windows(through, tomorrow, history=True)
    if len(history) > BACKFILL_CHUNKS_PER_RUN:
        return history[:BACKFILL_CHUNKS_PER_RUN], False
    return history, True


def _reference(db: Session, client: PosExportClient, link: Link) -> tuple[dict[str, str], dict[str, str]]:
    outlets_rows = list(client.rows(link.store, "outlets"))
    user_rows = list(client.rows(link.store, "users"))
    method_rows = list(client.rows(link.store, "payment_methods"))
    outlet_map = mirror.outlets(db, link.id, outlets_rows)
    user_map = mirror.users(db, link.id, outlet_map, user_rows)
    mirror.payment_methods(db, outlet_map, method_rows)
    db.commit()
    return outlet_map, user_map


def refresh_users(db: Session, client: PosExportClient, link: Link) -> None:
    """Hanya pengguna kasir, supaya izin masuk yang baru diberi di kasir langsung terlihat di halaman Anggota."""
    rows = list(client.rows(link.store, "users"))
    mirror.users(db, link.id, mirror.outlet_map(db, link.id), rows)
    db.commit()


def _window(db: Session, client: PosExportClient, link: Link, maps: tuple[dict[str, str], dict[str, str]], window: Window, streams: Iterable[str] = RANGED_STREAMS) -> None:
    fetched: dict[str, list[Row]] = {stream: list(client.rows(link.store, stream, window.start, window.until)) for stream in RANGED_STREAMS if stream in streams}
    outlet_map, user_map = maps
    changes = mirror.Changes()
    if "expenses" in fetched:
        mirror.expenses(db, outlet_map, fetched["expenses"], window.start, window.until, changes)
    for stream in RANGED_PEOPLE:
        if stream in fetched:
            mirror.people(db, stream, outlet_map, user_map, fetched[stream], window.start, window.until)
    if "daily" in fetched:
        mirror.daily(db, outlet_map, fetched["daily"], window.start, window.until, changes)
    if "category_daily" in fetched:
        mirror.category_daily(db, outlet_map, fetched["category_daily"], window.start, window.until)
    if "ingredient_cards" in fetched:
        stock_value.mark(db, mirror.ingredient_cards(db, outlet_map, fetched["ingredient_cards"], window.start, window.until))
    for expense_id in sorted(changes.expense_ids):
        sync_expense_settlement(db, pos_expense_id=expense_id)
    days = sorted(changes.days)
    for offset in range(0, len(days), RECOMPUTE_BATCH):
        recompute.request_recompute(db, days[offset : offset + RECOMPUTE_BATCH])
    db.execute(SUCCEEDED, {"link": link.id, "stream": HISTORY_STREAM, "through": window.until if window.advances_history else None})
    db.commit()


@dataclass
class _Pull:
    """Hari per aliran yang harus ditarik ulang, dan aliran yang seluruh riwayatnya ditarik ulang."""

    days: dict[str, set[date]] = field(default_factory=dict[str, set[date]])
    whole: set[str] = field(default_factory=set[str])

    def add(self, change: Change) -> None:
        streams = SOURCE_STREAMS.get(change.source)
        if streams is None:
            # Sumber yang belum dikenal Management (kasir lebih baru): seluruh riwayat ditarik ulang, bukan dibiarkan.
            log.warning("unknown cashier change source; pulling whole history", extra={"source": change.source})
            self.whole.update(RANGED_STREAMS)
            return
        for stream in streams:
            if change.business_day is None:
                self.whole.add(stream)
                continue
            self.days.setdefault(stream, set()).add(change.business_day)

    def windows(self, first_day: date | None, tomorrow: date) -> list[tuple[Window, frozenset[str]]]:
        """Rentang yang ditarik beserta alirannya: hari yang berurutan digabung, rentang yang sama dipakai bersama beberapa aliran."""
        wanted: dict[Window, set[str]] = {}
        for stream in self.whole:
            for window in _windows(first_day, tomorrow, history=False) if first_day else []:
                wanted.setdefault(window, set()).add(stream)
        for stream, days in self.days.items():
            if stream in self.whole:
                continue
            for window in _spans(sorted(days)):
                wanted.setdefault(window, set()).add(stream)
        return sorted(((window, frozenset(streams)) for window, streams in wanted.items()), key=lambda item: (item[0].start, item[0].until))


def _spans(days: Sequence[date]) -> list[Window]:
    """Hari berurutan menjadi satu rentang, paling panjang CHUNK_DAYS hari."""
    spans: list[Window] = []
    for day in days:
        last = spans[-1] if spans else None
        if last is not None and last.until == day and (last.until - last.start).days < CHUNK_DAYS:
            spans[-1] = Window(last.start, day + timedelta(days=1))
            continue
        spans.append(Window(day, day + timedelta(days=1)))
    return spans


def setup_started(db: Session, link: Link) -> bool:
    """Setup awal toko pernah dimulai lewat tombol Sinkronkan; sebelum itu catatan perubahan kasir dibiarkan menunggu."""
    started = db.execute(STATE, {"link": link.id, "stream": HISTORY_STREAM}).first() is not None
    db.commit()
    return started


def follow(db: Session, client: PosExportClient, link: Link, changes: Sequence[Change]) -> bool:
    """Menarik tepat hari usaha yang tercatat berubah di kasir, berapa pun umurnya; True bila ada yang ditarik.

    Toko yang setup-nya dimulai sebelum catatan perubahan kasir ada ditarik ulang seluruh riwayatnya sekali, karena perubahan
    hari lama sejak tarikan terakhirnya tidak tercatat di mana pun; catatan yang terbaca bersamaan ikut tercakup tarikan itu.
    """
    following = db.execute(STATE, {"link": link.id, "stream": FOLLOWING_STREAM}).first() is not None
    db.commit()
    if following and not changes:
        return False
    pull = _Pull()
    if following:
        for change in changes:
            pull.add(change)
    else:
        pull.whole.update(RANGED_STREAMS)
    try:
        tomorrow = _tomorrow(db)
        maps = _reference(db, client, link)
        for window, streams in pull.windows(_first_day(client, link) if pull.whole else None, tomorrow):
            _window(db, client, link, maps, window, streams)
        if not following:
            _mark_following(db, link, tomorrow)
        return True
    except PosSyncError as error:
        db.rollback()
        db.execute(FAILED, {"link": link.id, "stream": HISTORY_STREAM, "code": error.code})
        db.commit()
        raise


def follow_absences(db: Session, client: PosExportClient, link: Link) -> datetime | None:
    """Alpa otomatis berlaku karena waktu, bukan karena tulisan di kasir, jadi hari-harinya ditanyakan lalu ditarik; kembali saat alpa berikutnya berlaku."""
    following = db.execute(LAST_CHECK, {"link": link.id, "stream": FOLLOWING_STREAM}).scalar()
    checked = db.execute(LAST_CHECK, {"link": link.id, "stream": ABSENCES_STREAM}).scalar()
    db.commit()
    after = checked or following
    if after is None:
        return None
    found = client.absence_times(link.store, after)
    if found.due_days:
        tomorrow = _tomorrow(db)
        maps = _reference(db, client, link)
        pull = _Pull(days={stream: set(found.due_days) for stream in SOURCE_STREAMS["schedules"]})
        for window, streams in pull.windows(None, tomorrow):
            _window(db, client, link, maps, window, streams)
    db.execute(ABSENCES_CHECKED, {"link": link.id, "stream": ABSENCES_STREAM, "checked_at": found.checked_at})
    db.commit()
    if found.due_days:
        live.hub.publish(link.business_id)
    return found.next_at


def _mark_following(db: Session, link: Link, through: date) -> None:
    db.execute(SUCCEEDED, {"link": link.id, "stream": FOLLOWING_STREAM, "through": through})
    db.commit()


def run(db: Session, client: PosExportClient, link: Link) -> bool:
    """Satu langkah setup untuk satu toko di usaha aktif sesi database; kegagalan dicatat di status sinkron lalu diteruskan ke pemanggil."""
    try:
        maps = _reference(db, client, link)
        windows, complete = _plan(db, client, link)
        for window in windows:
            _window(db, client, link, maps, window)
        if complete:
            _mark_following(db, link, _tomorrow(db))
        return complete
    except PosSyncError as error:
        db.rollback()
        db.execute(FAILED, {"link": link.id, "stream": HISTORY_STREAM, "code": error.code})
        db.commit()
        raise
