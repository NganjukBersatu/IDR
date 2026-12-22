"""Sinkron otomatis: Management mendengar kanal commit kasir di Redis yang sama dengan layar POS, lalu mengolah catatan perubahan kasir.

Tidak ada penarikan berkala. Kasir menerbitkan {toko, tabel, cabang} ke kanal `live:changes` setiap commit (template/backend/app/core/live.py)
dan, di transaksi yang sama, database kasir mencatat hari usaha yang berubah. Pesan Redis hanya bel: pendengar di sini tidur sampai bel
berbunyi, lalu satu pekerja membaca catatan toko itu, menarik tepat hari-hari itu lewat sync.follow(), dan menghapus catatan yang sudah
diolah. Bel yang terlewat (API mati, kanal putus) tidak menghilangkan apa pun, karena catatannya tetap tinggal di kasir; saat API menyala
dan setelah kanal tersambung ulang, catatan semua toko tertaut dibaca sekali.

Alpa otomatis berlaku karena waktu (shift lewat tanpa absen), tanpa tulisan apa pun di kasir. Setiap kali toko diolah, kasir memberi tahu
kapan alpa berikutnya berlaku, dan satu pengatur waktu membangunkan toko itu tepat pada saat tersebut, sekali, bukan berkala.
"""

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, ValidationError
from redis import Redis, RedisError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import live
from app.core.database import SessionLocal, act_as, engine
from app.ledger import daily
from app.pos_sync import sync
from app.pos_sync.client import CHANGES_PAGE, PosExportClient, PosSyncError

log = logging.getLogger("management.pos_follower")

# Nama kanal milik kasir (live.CHANNEL di backend POS); keduanya harus sama.
CHANNEL = "live:changes"
# get_message bangun tiap 10 detik hanya untuk memeriksa koneksi Redis yang mati diam-diam, bukan untuk mencari perubahan.
HEALTH_CHECK_SECONDS = 10
RECONNECT_SECONDS = 1
CONNECT_TIMEOUT_SECONDS = 3
# Tabel kasir yang ikut dicatat; commit yang hanya menyentuh tabel lain tidak membangunkan pekerja.
WATCHED_TABLES = frozenset(sync.SOURCE_STREAMS)
# Satu bel mengolah paling banyak sekian halaman catatan; sisanya diolah bel berikutnya, jadi satu toko tidak menahan toko lain terlalu lama.
MAX_PAGES_PER_WAKE = 100
# Jeda paling pendek sebelum pengatur waktu alpa bangun; jam Management yang sedikit mendahului jam kasir tidak membuatnya berputar cepat.
MIN_ALARM_DELAY = timedelta(seconds=5)

ACTIVE_LINKS = text("SELECT id, business_id, pos_store_external_id FROM store_links WHERE unlinked_at IS NULL AND pos_store_external_id = :store ORDER BY id")
ACTIVE_STORES = text("SELECT DISTINCT pos_store_external_id FROM store_links WHERE unlinked_at IS NULL ORDER BY pos_store_external_id")
# Kunci per usaha yang sama dengan tombol Sinkronkan; pekerja ini menunggu gilirannya, tombol yang bentrok dijawab "sedang berjalan".
LOCK = text("SELECT pg_advisory_lock(hashtextextended(:business, 0))")
UNLOCK = text("SELECT pg_advisory_unlock(hashtextextended(:business, 0))")
# Koneksi kunci menunggu giliran tanpa batas waktu, lalu batas bawaannya dipulihkan sebelum kembali ke pool.
NO_TIMEOUTS = (text("SET lock_timeout = 0"), text("SET statement_timeout = 0"))
DEFAULT_TIMEOUTS = (text("RESET lock_timeout"), text("RESET statement_timeout"))


class PosChange(BaseModel):
    """Isi pesan commit kasir; nama cabang dan kunci lain yang mungkin ditambah kasir kelak diabaikan."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    store: str | None
    tables: tuple[str, ...]


class Follower:
    """Antrean toko yang menunggu diolah, satu entri per toko; pendengar mengisi, pekerja mengosongkan."""

    def __init__(self, url: str) -> None:
        self._redis = Redis.from_url(url, socket_connect_timeout=CONNECT_TIMEOUT_SECONDS, health_check_interval=HEALTH_CHECK_SECONDS)
        self._stopping = threading.Event()
        self._threads = (
            threading.Thread(target=self._listen, name="pos-follow-listen"),
            threading.Thread(target=self._work, name="pos-follow-work"),
            threading.Thread(target=self._ring_alarms, name="pos-follow-alarm"),
        )
        self._wake = threading.Condition()
        # Bel yang berbunyi berkali-kali selama toko itu sedang diolah cukup diingat sekali.
        self._pending: dict[str, None] = {}
        # Toko → saat alpa berikutnya berlaku; satu alarm per toko, ditimpa setiap kali toko diolah.
        self._alarms: dict[str, datetime] = {}

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        """Tarikan yang sedang berjalan diselesaikan dulu; pendengar berhenti paling lambat satu pemeriksaan koneksi kemudian."""
        with self._wake:
            self._stopping.set()
            self._wake.notify_all()
        for thread in self._threads:
            thread.join()

    def _queue(self, store: str) -> None:
        with self._wake:
            self._pending[store] = None
            self._wake.notify_all()

    def _queue_every_store(self) -> None:
        with SessionLocal() as db:
            stores = [str(row.pos_store_external_id) for row in db.execute(ACTIVE_STORES)]
            db.commit()
        for store in stores:
            self._queue(store)

    def _heard(self, data: object) -> None:
        if not isinstance(data, str | bytes):
            return
        try:
            change = PosChange.model_validate_json(data)
        except ValidationError:
            log.warning("pos change ignored: unreadable message")
            return
        # Tulis tanpa konteks toko hanya ada di deploy kasir satu toko, yang tidak punya tautan Management.
        if change.store is None:
            return
        if WATCHED_TABLES.intersection(change.tables):
            self._queue(change.store)

    def _listen(self) -> None:
        """Menyalin pendengar kanal kasir (Relay.listen): tidur sampai pesan datang, tersambung ulang bila kanal putus."""
        while not self._stopping.is_set():
            try:
                with self._redis.pubsub(ignore_subscribe_messages=True) as channel:
                    channel.subscribe(CHANNEL)
                    # Catatan yang belnya tidak terdengar (API baru menyala atau kanal sempat putus) dibaca sekali untuk semua toko.
                    self._queue_every_store()
                    while not self._stopping.is_set():
                        # Stub redis-py tidak bertipe penuh; isi pesan divalidasi PosChange di _heard.
                        message = channel.get_message(timeout=HEALTH_CHECK_SECONDS)  # pyright: ignore[reportUnknownVariableType]
                        if message is not None:
                            self._heard(message.get("data"))  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
            except RedisError:
                log.warning("pos change channel lost; reconnecting")
                self._stopping.wait(RECONNECT_SECONDS)
            except Exception:
                # Batas proses latar: kegagalan tak terduga dicatat lengkap lalu kanal disambung ulang (aturan 7.7.7).
                log.exception("pos change listener failed")
                self._stopping.wait(RECONNECT_SECONDS)

    def _set_alarm(self, store: str, at: datetime | None) -> None:
        with self._wake:
            if at is None:
                self._alarms.pop(store, None)
            else:
                self._alarms[store] = max(at, datetime.now(UTC) + MIN_ALARM_DELAY)
            self._wake.notify_all()

    def _ring_alarms(self) -> None:
        """Tidur sampai alarm paling awal; bukan penarikan berkala, karena tanpa alarm benang ini tidur sampai dibangunkan."""
        with self._wake:
            while not self._stopping.is_set():
                if not self._alarms:
                    self._wake.wait()
                    continue
                store, at = min(self._alarms.items(), key=lambda alarm: alarm[1])
                delay = (at - datetime.now(UTC)).total_seconds()
                if delay > 0:
                    self._wake.wait(delay)
                    continue
                del self._alarms[store]
                self._pending[store] = None
                self._wake.notify_all()

    def _next(self) -> str | None:
        with self._wake:
            while not self._pending and not self._stopping.is_set():
                self._wake.wait()
            if self._stopping.is_set():
                return None
            store = next(iter(self._pending))
            del self._pending[store]
            return store

    def _work(self) -> None:
        while (store := self._next()) is not None:
            try:
                _follow_store(store, self._set_alarm)
            except Exception:
                # Batas proses latar: satu toko yang gagal tidak menghentikan toko berikutnya (aturan 7.7.7).
                log.exception("pos follow failed: store=%s", store)


def _follow_store(store: str, set_alarm: Callable[[str, datetime | None], None]) -> None:
    with SessionLocal() as db:
        links = [sync.Link(str(row.id), str(row.business_id), str(row.pos_store_external_id)) for row in db.execute(ACTIVE_LINKS, {"store": store})]
        db.commit()
        if not links:
            return
        with PosExportClient() as client:
            for link in links:
                try:
                    set_alarm(store, _follow_link(db, client, link))
                except PosSyncError as error:
                    # Kegagalan sudah dicatat di status sinkron tautan itu; tautan lain toko yang sama tetap dikerjakan.
                    db.rollback()
                    log.warning("pos follow failed: link=%s code=%s", link.id, error.code)


def _follow_link(db: Session, client: PosExportClient, link: sync.Link) -> datetime | None:
    act_as(db, account_id=None, business_id=link.business_id)
    with engine.connect() as lock:
        key = {"business": link.business_id}
        for statement in NO_TIMEOUTS:
            lock.execute(statement)
        lock.execute(LOCK, key)
        lock.commit()
        try:
            _drain(db, client, link)
            return sync.follow_absences(db, client, link)
        finally:
            lock.execute(UNLOCK, key)
            for statement in DEFAULT_TIMEOUTS:
                lock.execute(statement)
            lock.commit()


def _drain(db: Session, client: PosExportClient, link: sync.Link) -> None:
    """Catatan dihapus di kasir hanya setelah hari-harinya tertulis di Management; yang gagal di tengah dibaca lagi di bel berikutnya."""
    if not sync.setup_started(db, link):
        return
    for _ in range(MAX_PAGES_PER_WAKE):
        found = client.changes(link.store)
        if sync.follow(db, client, link, found):
            daily.settle(db)
            db.commit()
            live.hub.publish(link.business_id)
        if found:
            client.acknowledge(link.store, [change.id for change in found])
        if len(found) < CHANGES_PAGE:
            return
    log.warning("pos follow paused: more cashier changes wait for the next commit", extra={"link": link.id})
