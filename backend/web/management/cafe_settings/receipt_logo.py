"""Logo struk satu cabang: pratinjau hasil cetak, simpan, kembali ke logo bawaan, dan baca."""
import uuid

from app.core import branch_settings, uploads
from app.core.errors import DomainError
from app.core.receipts import logo
from app.core.uploads import UploadedFile
from app.models.cafe_settings import CafeSettings
from sqlalchemy.orm import Session

from web.management.cafe_settings import messages, service
from web.management.cafe_settings.constants import LOGO_FOLDER
from web.management.cafe_settings.upload import RULE

NOT_FOUND = 404


def preview(image: UploadedFile) -> bytes:
    """PNG persis seperti yang akan tercetak; tidak menyimpan apa pun."""
    return logo.printable_png(image.content)


def save(db: Session, outlet_id: str, image: UploadedFile) -> CafeSettings:
    """Berkas baru selalu bernama baru, lalu yang lama dibuang setelah barisnya tersimpan."""
    printable = UploadedFile(image.kind, logo.PNG_EXTENSION, logo.printable_png(image.content))
    service.read(db, outlet_id)
    path = f"{LOGO_FOLDER}/{outlet_id}/{uuid.uuid4()}{logo.PNG_EXTENSION}"
    # Disimpan sebelum baris dikunci, supaya kunci tidak ditahan selama mengunggah ke penyimpanan.
    uploads.store(db, path, printable, RULE)
    row = _locked(db, branch_settings.ensure(db, outlet_id))
    previous = row.receipt_logo_path
    row.receipt_logo_path = path
    row.receipt_logo_version += 1
    db.commit()
    uploads.discard(db, previous)
    return row


def remove(db: Session, outlet_id: str) -> CafeSettings:
    """Kembali ke logo bawaan aplikasi tablet; versi tetap naik supaya printer menyimpan ulang logonya."""
    row = service.read(db, outlet_id)
    if row is None or row.receipt_logo_path is None:
        raise DomainError(messages.LOGO_NOT_SET, status=NOT_FOUND)
    _locked(db, row)
    if row.receipt_logo_path is None:
        raise DomainError(messages.LOGO_NOT_SET, status=NOT_FOUND)
    previous = row.receipt_logo_path
    row.receipt_logo_path = None
    row.receipt_logo_version += 1
    db.commit()
    uploads.discard(db, previous)
    return row


def current(db: Session, outlet_id: str) -> bytes:
    row = service.read(db, outlet_id)
    stored = uploads.read(db, row.receipt_logo_path) if row is not None and row.receipt_logo_path else None
    if stored is None:
        raise DomainError(messages.LOGO_NOT_SET, status=NOT_FOUND)
    return stored[0]


def _locked(db: Session, row: CafeSettings) -> CafeSettings:
    """Dua penggantian bersamaan antre di baris ini, supaya versi selalu naik dan berkas lama tidak tertinggal."""
    db.refresh(row, with_for_update=True)
    return row
