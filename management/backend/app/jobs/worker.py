"""Proses latar Management: penyusutan bulanan, sisa jurnal yang tertunda, dan pembersihan kunci idempotensi, sekali sehari.

Data POS tidak ditarik di sini; setelah setup awal lewat tombol Ambil data awal, data masuk sendiri lewat app.pos_sync.follower. Berjalan sebagai thread di dalam proses API (app.main);
hanya satu replika di seluruh deploy yang bekerja (advisory lock Postgres sebagai pemimpin, aturan 16.6.4).
Saat API berhenti, usaha yang sedang dikerjakan diselesaikan dulu (aturan 11.7).
"""

import logging
import threading

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, act_as, engine
from app.core.idempotency import cleanup_expired
from app.fixed_assets.service import book_due
from app.ledger import daily

log = logging.getLogger("management.worker")

INTERVAL_SECONDS = 86_400
# Kunci pemimpin: angka tetap milik proses ini; tidak dipakai bagian lain.
LEADER_LOCK = 742_115_001
# Kunci idempotensi per putaran dibatasi supaya satu usaha tidak menahan usaha lain.
CLEANUP_LIMIT = 1000

# Setiap usaha lahir dari tautan toko, jadi usaha yang semua tautannya sudah dilepas tetap ikut.
BUSINESSES = text("SELECT DISTINCT business_id FROM store_links ORDER BY business_id")


def _one_business(db: Session, business_id: str) -> None:
    act_as(db, account_id=None, business_id=business_id)
    daily.settle(db)
    book_due(db)
    db.commit()
    cleanup_expired(db, CLEANUP_LIMIT)
    db.commit()


def _run_once(stopping: threading.Event) -> None:
    with SessionLocal() as db:
        businesses = [str(row.business_id) for row in db.execute(BUSINESSES)]
        db.commit()
        for business_id in businesses:
            if stopping.is_set():
                return
            try:
                _one_business(db, business_id)
            except Exception:
                # Batas proses latar: kegagalan tak terduga satu usaha dicatat lengkap, usaha berikutnya tetap dikerjakan (aturan 7.7.7).
                db.rollback()
                log.exception("business run failed: business=%s", business_id)


def run_until_stopped(stopping: threading.Event) -> None:
    with engine.connect() as leader:
        while not stopping.is_set():
            if leader.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": LEADER_LOCK}).scalar():
                leader.commit()
                break
            leader.commit()
            stopping.wait(INTERVAL_SECONDS)
        while not stopping.is_set():
            try:
                _run_once(stopping)
            except Exception:
                # Batas proses latar: putaran yang gagal dicatat, putaran berikutnya mengejar yang tertinggal (aturan 7.7.7).
                log.exception("daily run failed")
            stopping.wait(INTERVAL_SECONDS)
