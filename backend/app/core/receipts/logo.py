"""Logo kepala struk printer termal: gambar apa pun menjadi hitam-putih selebar 200 titik dan setinggi gambarnya (kelipatan 8, maksimal 200), format yang sama dengan app/scripts/receipt_logo.py."""
import cv2
import numpy as np

from app.core.errors import DomainError

SIDE_DOTS = 200
# FS q di printer menghitung tinggi gambar tersimpan per 8 titik.
ROW_UNIT = 8
# Titik PNG tersimpan bernilai 0 atau 255, jadi ambang apa pun di antaranya membacanya dengan benar.
DARK_BELOW = 160
# Piksel yang lebih gelap dari ini dihitung bagian logo saat memotong margin; derau tipis di latar putih tidak ikut.
INK_BELOW = 230
OPAQUE = 255
# Penjaga memori: gambar sebesar ini tidak pernah berupa logo, dan membukanya bisa menghabiskan memori server.
MAX_SOURCE_PIXELS = 40_000_000
PNG_EXTENSION = ".png"

NOT_AN_IMAGE = "Logo tidak dapat dibaca. Unggah gambar PNG, JPG, atau WebP."
TOO_LARGE = "Ukuran gambar logo terlalu besar. Gunakan gambar maksimal 40 megapiksel."
BLANK = "Logo tidak terlihat setelah diubah menjadi hitam-putih. Gunakan logo hitam di atas latar putih."


def printable_png(content: bytes) -> bytes:
    """Logo yang siap cetak sebagai PNG hitam-putih, dengan margin kosong dipotong supaya logo memenuhi lebar atau tinggi 200 titik."""
    dots = _dots(content)
    ok, buffer = cv2.imencode(PNG_EXTENSION, np.where(dots, 0, OPAQUE).astype(np.uint8))
    if not ok:
        raise DomainError(NOT_AN_IMAGE)
    return buffer.tobytes()


def packed_rows(png: bytes) -> bytes:
    """Titik logo tersimpan per baris, 8 titik per byte dengan bit tertinggi di kiri, seperti yang dibaca tablet."""
    image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape[1] != SIDE_DOTS or not ROW_UNIT <= image.shape[0] <= SIDE_DOTS or image.shape[0] % ROW_UNIT:
        raise ValueError("stored receipt logo is not 200 dots wide with a height in steps of 8")
    return np.packbits(image < DARK_BELOW, axis=1).tobytes()


def _dots(content: bytes) -> np.ndarray:
    gray = _gray_on_white(content)
    dark = gray < INK_BELOW
    rows = np.flatnonzero(dark.any(axis=1))
    columns = np.flatnonzero(dark.any(axis=0))
    if rows.size == 0:
        raise DomainError(BLANK)
    cropped = gray[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    height, width = cropped.shape
    scale = SIDE_DOTS / max(height, width)
    fitted = cv2.resize(cropped, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)
    # Tinggi kanvas hanya setinggi logo, supaya logo lebar tidak menyisakan kertas kosong.
    canvas_rows = -(-fitted.shape[0] // ROW_UNIT) * ROW_UNIT
    canvas = np.full((canvas_rows, SIDE_DOTS), OPAQUE, np.uint8)
    top = (canvas_rows - fitted.shape[0]) // 2
    left = (SIDE_DOTS - fitted.shape[1]) // 2
    canvas[top : top + fitted.shape[0], left : left + fitted.shape[1]] = fitted
    # Batas hitam dipilih dari gambarnya sendiri (Otsu), supaya logo berwarna terang seperti emas tidak hilang menjadi putih.
    level, _ = cv2.threshold(fitted, 0, OPAQUE, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    dots = canvas < max(level, 1)
    if not dots.any():
        raise DomainError(BLANK)
    return dots


def _gray_on_white(content: bytes) -> np.ndarray:
    """Abu-abu dengan bagian transparan dianggap putih, karena kertas struk putih."""
    image = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise DomainError(NOT_AN_IMAGE)
    if image.shape[0] * image.shape[1] > MAX_SOURCE_PIXELS:
        raise DomainError(TOO_LARGE)
    if np.issubdtype(image.dtype, np.floating):
        # OpenCV membaca gambar pecahan (HDR, EXR) dalam rentang 0 sampai 1.
        image = np.clip(np.nan_to_num(image) * OPAQUE, 0, OPAQUE).astype(np.uint8)
    elif image.dtype != np.uint8:
        image = cv2.convertScaleAbs(image, alpha=OPAQUE / np.iinfo(image.dtype.name).max)
    if image.ndim == 2:
        return image
    if image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / OPAQUE
        image = (image[:, :, :3].astype(np.float32) * alpha + OPAQUE * (1 - alpha)).astype(np.uint8)
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
