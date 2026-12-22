"""Where the service's own log lines go: every logger under "cafe" writes to standard output, which Railway shows and keeps."""
import logging
import sys

from app.core import stores

ROOT = "cafe"
FORMAT = "%(levelname)s %(name)s store=%(store)s: %(message)s"
NO_STORE = "-"


class StoreField(logging.Filter):
    """Setiap catatan membawa toko permintaannya (aturan 24.4.2), supaya kejadian satu toko bisa dilacak tanpa tercampur."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.store = stores.current() or NO_STORE
        return True


def install() -> None:
    logger = logging.getLogger(ROOT)
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(FORMAT))
    handler.addFilter(StoreField())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
