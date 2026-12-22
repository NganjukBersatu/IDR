"""Gambar dari alamat luar menjadi berkas toko sendiri: jenis dibaca dari isi, lalu diencode ulang tanpa metadata (aturan 10.3)."""
from concurrent.futures import ThreadPoolExecutor, wait
from io import BytesIO

from sqlalchemy.orm import Session

from app.core.remote_media.fetch import RemoteFetchError, fetch
from app.core.uploads.file import KIND_PHOTO, UploadedFile

MAX_IMAGE_BYTES = 15 * 1024 * 1024
# Batas piksel dibaca dari kepala berkas sebelum didekode, supaya gambar kecil berisi piksel raksasa tidak menghabiskan memori.
MAX_IMAGE_PIXELS = 40_000_000
ACCEPT_IMAGES = "image/*"
JPEG_QUALITY = 90
JPEG_EXTENSION = ".jpg"
PNG_EXTENSION = ".png"
TRANSPARENT_MODES = frozenset({"RGBA", "LA", "PA"})
# Beberapa tautan diambil bersamaan supaya satu simpan tidak menunggu satu per satu; jumlahnya dibatasi agar tidak membanjiri situs sumber.
PARALLEL_DOWNLOADS = 4
# Tenggat seluruh tautan dalam satu simpan: dengan 4 bersamaan dan tenggat 15 detik per tautan, 10 tautan selesai dalam 3 putaran.
BATCH_DEADLINE_SECONDS = 45


def _reencoded(content: bytes) -> UploadedFile:
    from PIL import Image, ImageOps
    from pillow_heif import register_heif_opener

    register_heif_opener()
    try:
        with Image.open(BytesIO(content)) as opened:
            width, height = opened.size
            if width * height > MAX_IMAGE_PIXELS:
                raise RemoteFetchError("too many pixels")
            upright = ImageOps.exif_transpose(opened)
            transparent = upright.mode in TRANSPARENT_MODES or (upright.mode == "P" and "transparency" in upright.info)
            out = BytesIO()
            # Disimpan tanpa exif dan info lain, jadi lokasi atau data kamera dari berkas asli tidak ikut.
            if transparent:
                upright.convert("RGBA").save(out, format="PNG")
                return UploadedFile(KIND_PHOTO, PNG_EXTENSION, out.getvalue())
            upright.convert("RGB").save(out, format="JPEG", quality=JPEG_QUALITY)
            return UploadedFile(KIND_PHOTO, JPEG_EXTENSION, out.getvalue())
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise RemoteFetchError("not a readable image") from error


def _released(db: Session) -> None:
    """Transaksi baca yang sedang terbuka ditutup dulu (aturan 4.10.1): unduhan bisa belasan detik, dan pool koneksi kecil."""
    if db.new or db.dirty or db.deleted:
        raise RuntimeError("remote image downloaded in the middle of a write")
    db.commit()


def _image(url: str) -> UploadedFile:
    return _reencoded(fetch(url, MAX_IMAGE_BYTES, ACCEPT_IMAGES))


def _image_or_error(url: str) -> UploadedFile | RemoteFetchError:
    try:
        return _image(url)
    except RemoteFetchError as error:
        return error


def downloaded_image(db: Session, url: str) -> UploadedFile:
    """Gambar dari alamat itu, siap disimpan; RemoteFetchError bila tidak bisa atau tidak boleh diambil."""
    _released(db)
    return _image(url)


def downloaded_images(db: Session, urls: list[str]) -> dict[str, UploadedFile | RemoteFetchError]:
    """Setiap alamat dengan gambarnya atau alasan gagalnya; yang belum selesai saat tenggat dianggap gagal."""
    _released(db)
    pool = ThreadPoolExecutor(max_workers=PARALLEL_DOWNLOADS, thread_name_prefix="remote-image")
    futures = {pool.submit(_image_or_error, url): url for url in urls}
    done, _ = wait(futures, timeout=BATCH_DEADLINE_SECONDS)
    # Unduhan yang masih berjalan dibiarkan selesai sendiri di latar; setiap unduhan sudah dibatasi tenggat 15 detik dan 15 MB.
    pool.shutdown(wait=False, cancel_futures=True)
    return {url: future.result() if future in done else RemoteFetchError("batch deadline") for future, url in futures.items()}
