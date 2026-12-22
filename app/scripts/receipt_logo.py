"""Membuat dua berkas logo struk printer, beserta gambar pratinjaunya untuk web, dari satu gambar logo, supaya logo klien bisa diganti tanpa menyusun byte dengan tangan.

    python app/scripts/receipt_logo.py app/core/src/commonMain/composeResources/drawable/brand_logo.png
    python app/scripts/receipt_logo.py clients/<klien>/files/app/core/src/commonMain/composeResources/drawable/brand_logo.png <klien>

Dengan nama klien, berkas keluarannya ditulis ke clients/<klien>/files, tempat logo bawaan klien tinggal.

Membutuhkan opencv-python-headless, yang sudah ada di backend/requirements.txt. Ini logo bawaan aplikasi; logo per cabang diunggah dari web Pengaturan outlet.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

SIDE_DOTS = 200
SIDE_BYTES = SIDE_DOTS // 8
BAND_ROWS = 24
# FS q menghitung tinggi gambar tersimpan per 8 titik.
ROW_UNIT = 8
# Piksel yang lebih gelap dari ambang ini dicetak hitam, sama dengan kasir web.
DARK_BELOW = 160
# Piksel lebih gelap dari ambang ini dianggap tinta; selebihnya margin kosong yang dipotong, sama dengan logo unggahan cabang di backend.
INK_BELOW = 230
OUTPUT = Path(__file__).resolve().parents[1] / "core/src/commonMain/composeResources/files/receipt"
# Logo bawaan yang ditampilkan kartu Logo struk di web saat cabang belum mengunggah logonya sendiri.
WEB_PREVIEW = Path(__file__).resolve().parents[2] / "web/src/lib/assets/logo/receipt-logo-default.png"


def dots_of(source: Path) -> np.ndarray:
    """Margin kosong gambar dipotong, lalu gambar apa pun diperkecil utuh ke kotak 200 x 200 titik hitam-putih; tinggi kanvas hanya setinggi gambar (kelipatan 8), supaya logo lebar tidak menyisakan kertas kosong."""
    image = cv2.imread(str(source), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Gambar tidak bisa dibaca: {source}")
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / 255
        image = (image[:, :, :3].astype(np.float32) * alpha + 255 * (1 - alpha)).astype(np.uint8)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    ink = gray < INK_BELOW
    rows, columns = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    if rows.size == 0:
        raise SystemExit(f"Gambar tidak berisi tinta: {source}")
    gray = gray[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    height, width = gray.shape
    scale = SIDE_DOTS / max(height, width)
    fitted = cv2.resize(gray, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)
    rows = -(-fitted.shape[0] // ROW_UNIT) * ROW_UNIT
    canvas = np.full((rows, SIDE_DOTS), 255, np.uint8)
    top = (rows - fitted.shape[0]) // 2
    left = (SIDE_DOTS - fitted.shape[1]) // 2
    canvas[top : top + fitted.shape[0], left : left + fitted.shape[1]] = fitted
    return canvas < DARK_BELOW


def full_bytes(dots: np.ndarray) -> bytes:
    """Rata tengah, raster GS v 0 per pita 24 baris, lalu baris baru: dikirim utuh di setiap struk."""
    out = bytearray(b"\x1ba\x01")
    for start in range(0, dots.shape[0], BAND_ROWS):
        band = dots[start : start + BAND_ROWS]
        out += b"\x1dv0\x00" + bytes([SIDE_BYTES, 0, band.shape[0], 0]) + np.packbits(band, axis=1).tobytes()
    return bytes(out + b"\n")


def stored_bytes(dots: np.ndarray) -> bytes:
    """Perintah FS q yang menyimpan gambar nomor 1 di memori printer; datanya kolom demi kolom."""
    return b"\x1cq\x01" + bytes([SIDE_BYTES, 0, dots.shape[0] // ROW_UNIT, 0]) + np.packbits(dots.T, axis=1).tobytes()


def main() -> None:
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    output, preview = OUTPUT, WEB_PREVIEW
    if len(sys.argv) == 3:
        client = Path(__file__).resolve().parents[3] / "clients" / sys.argv[2] / "files"
        output = client / "app" / OUTPUT.relative_to(Path(__file__).resolve().parents[1])
        preview = client / "web/src/lib/assets/logo/receipt-logo-default.png"
    dots = dots_of(Path(sys.argv[1]))
    output.mkdir(parents=True, exist_ok=True)
    (output / "logo-struk-200.bin").write_bytes(full_bytes(dots))
    (output / "logo-struk-200-nv.bin").write_bytes(stored_bytes(dots))
    if not cv2.imwrite(str(preview), np.where(dots, 0, 255).astype(np.uint8)):
        raise SystemExit(f"Gambar pratinjau web tidak bisa ditulis: {preview}")
    print(f"Logo struk ditulis ke {output} dan {preview} ({int(dots.sum())} titik hitam, {dots.shape[0]} baris).")


if __name__ == "__main__":
    main()
