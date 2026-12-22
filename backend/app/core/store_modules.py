"""Fitur khusus yang dinyalakan operator per toko (stores.modules); bawaannya mati, jadi toko lain tidak pernah melihatnya."""
from sqlalchemy import text
from sqlalchemy.orm import Session

CASH_COUNT = "cash_count"
KNOWN = (CASH_COUNT,)

IS_ENABLED = text("SELECT :module = ANY(modules) FROM stores WHERE id = current_setting('app.store_id', true)")


def enabled(db: Session, module: str) -> bool:
    """Apakah fitur itu menyala untuk toko konteks transaksi ini; dibaca dari database setiap kali, jadi saklar berlaku tanpa deploy."""
    return db.execute(IS_ENABLED, {"module": module}).scalar() is True
