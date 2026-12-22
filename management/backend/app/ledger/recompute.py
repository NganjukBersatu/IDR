"""Permintaan menyusun ulang jurnal harian untuk hari yang terkena perubahan data produk; dikerjakan `daily.settle`."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

# Satu permintaan per hari yang menunggu; permintaan ulang untuk hari yang sama tidak menambah baris.
REQUEST = text(
    "INSERT INTO ledger_recompute_requests (business_id, outlet_id, business_day) "
    "SELECT mgmt_business(), outlet_id, business_day FROM unnest(CAST(:outlets AS uuid[]), CAST(:days AS date[])) AS t(outlet_id, business_day) "
    "ON CONFLICT (business_id, outlet_id, business_day) DO NOTHING"
)
# Batas satu panggilan; hari lebih banyak dari ini dikirim pemanggil per batch.
BATCH_LIMIT = 1000


def request_recompute(db: Session, days: list[tuple[str, date]]) -> None:
    """Menandai (cabang, hari usaha) yang jurnal hariannya harus disusun ulang, di transaksi pemanggil."""
    if not days:
        return
    if len(days) > BATCH_LIMIT:
        raise ValueError(f"maksimal {BATCH_LIMIT} hari per panggilan")
    db.execute(REQUEST, {"outlets": [outlet for outlet, _ in days], "days": [day for _, day in days]})
