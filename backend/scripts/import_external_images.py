"""Sekali jalan per toko: gambar dari tautan luar yang masih tersimpan disalin ke penyimpanan toko itu sendiri.

Yang disalin: gambar tautan pengumuman, gambar `![...](https://...)` di slide SOP, dan gambar yang sama di draf SOP. Setelah ini
semua gambar dimuat dari asal milik sistem, sehingga CSP gambar web dan PWA boleh dipersempit (remote-media-design-2026-11-30.md).

    python scripts/import_external_images.py                     # menampilkan apa yang akan disalin, tidak menulis apa pun
    python scripts/import_external_images.py --tulis             # menyalin setelah Anda mengetik "ya"
    python scripts/import_external_images.py --tulis --toko <slug>   # wajib bila database berisi lebih dari satu toko

Versi SOP tidak dinaikkan, karena isinya tetap sama dan karyawan tidak perlu membaca ulang. Tautan yang gagal diambil dilaporkan
dan dibiarkan apa adanya; menjalankan ulang aman, karena yang sudah disalin tidak lagi berupa tautan luar.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core import stores  # noqa: E402
from app.core.catalog import promotions  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.errors import DomainError  # noqa: E402
from app.core.settings import settings  # noqa: E402
from app.models.cafe_promotion import CafePromotion  # noqa: E402
from app.models.sop import Sop, SopDraft  # noqa: E402
from scripts.create_owner import chosen_store  # noqa: E402
from web.management.sop import remote_images  # noqa: E402

CONFIRMATION = "ya"
WRITE_OPTION = "--tulis"
# Data lama tidak dibatasi 10 per simpan seperti editor, tetapi tetap dibatasi per SOP supaya satu SOP tidak berjalan tanpa akhir.
MAX_LINKS_PER_SOP = 200


def _linked_announcements(db) -> list[str]:
    rows = db.execute(select(CafePromotion.id, CafePromotion.image).where(CafePromotion.image.is_not(None))).all()
    return [row.id for row in rows if promotions.uploaded_path(row.image) is None]


def _draft_bodies(draft: SopDraft) -> list[str]:
    return [str(slide.get("body", "")) for slide in json.loads(draft.content).get("slides", [])]


def _plan(db) -> tuple[list[str], list[str], list[str]]:
    sops = [sop.id for sop in db.scalars(select(Sop)) if remote_images.remote_links([slide.body for slide in sop.slides])]
    drafts = [draft.id for draft in db.scalars(select(SopDraft)) if remote_images.remote_links(_draft_bodies(draft))]
    return _linked_announcements(db), sops, drafts


class PartlyCopied(Exception):
    """Sebagian gambar disalin, sebagian gagal; yang gagal tetap berupa tautan luar."""


def _failed_slides(failed: list[int]) -> None:
    if failed:
        raise PartlyCopied(f"gambar di slide {', '.join(map(str, failed))} tidak dapat diambil dan dibiarkan")


def _copy_sop(db, sop_id: str) -> None:
    bodies = [slide.body for slide in db.get(Sop, sop_id).slides]
    copied, failed = remote_images.copied_where_possible(db, bodies, MAX_LINKS_PER_SOP)
    sop = db.get(Sop, sop_id)
    for slide, body in zip(sop.slides, copied, strict=True):
        slide.body = body
    db.commit()
    _failed_slides(failed)


def _copy_draft(db, draft_id: str) -> None:
    copied, failed = remote_images.copied_where_possible(db, _draft_bodies(db.get(SopDraft, draft_id)), MAX_LINKS_PER_SOP)
    draft = db.get(SopDraft, draft_id)
    content = json.loads(draft.content)
    for slide, body in zip(content.get("slides", []), copied, strict=True):
        slide["body"] = body
    draft.content = json.dumps(content, ensure_ascii=False)
    db.commit()
    _failed_slides(failed)


def _run(db, write: bool) -> int:
    announcements, sops, drafts = _plan(db)
    print(f"Gambar tautan luar: {len(announcements)} pengumuman, {len(sops)} SOP, {len(drafts)} draf SOP.")
    if not write:
        print(f"Belum ada yang ditulis. Jalankan dengan {WRITE_OPTION} untuk menyalinnya.")
        return 0
    if not (announcements or sops or drafts):
        print("Tidak ada yang perlu disalin.")
        return 0
    # Transaksi baca rencana ditutup dulu, supaya tidak menahan koneksi selama menunggu jawaban.
    db.rollback()
    if input(f'Ketik "{CONFIRMATION}" untuk melanjutkan: ').strip().lower() != CONFIRMATION:
        print("Dibatalkan. Tidak ada yang diubah.")
        return 1
    failed = 0
    jobs = [("pengumuman", item, promotions.copy_linked_image) for item in announcements]
    jobs += [("SOP", item, _copy_sop) for item in sops] + [("draf SOP", item, _copy_draft) for item in drafts]
    for kind, item, copy in jobs:
        try:
            copy(db, item)
            print(f"  disalin  {kind} {item}")
        except DomainError as error:
            db.rollback()
            failed += 1
            print(f"  GAGAL    {kind} {item}: {error.message}")
        except PartlyCopied as partly:
            failed += 1
            print(f"  SEBAGIAN {kind} {item}: {partly}")
    print(f"Selesai: {len(jobs) - failed} disalin penuh, {failed} gagal atau hanya sebagian; tautan yang gagal dibiarkan apa adanya.")
    return 1 if failed else 0


def main() -> int:
    url = make_url(settings.database_url)
    print(f"Database: {url.host}:{url.port}/{url.database}")
    allowed, store = chosen_store(sys.argv[1:])
    if not allowed:
        return 1
    write = WRITE_OPTION in sys.argv[1:]
    if store is None:
        with SessionLocal() as db:
            return _run(db, write)
    with stores.using(store), SessionLocal() as db:
        return _run(db, write)


if __name__ == "__main__":
    sys.exit(main())
