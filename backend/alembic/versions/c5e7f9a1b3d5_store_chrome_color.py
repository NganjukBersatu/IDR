"""toko: warna bingkai (latar rail, kepala dasbor, kartu masuk) terpisah dari warna utama

Revision ID: c5e7f9a1b3d5
Revises: b4d6f8a0c2e3
Create Date: 2026-12-01 20:00:00.000000

Warna utama juga dipakai sebagai warna teks tautan dan tombol, jadi wajib terbaca di atas permukaan; bingkai besar butuh warnanya sendiri
supaya merek berwarna terang (misalnya kuning) bisa memakainya sebagai latar dengan isi gelap. Toko pertama mendapat nilai hasil render
(app.core.brand), toko lain memakai warna utama dan teks di atasnya sendiri, jadi tampilannya tidak berubah. Mode gelap tidak menyimpan
bingkai: pembaca merek menurunkannya dari permukaan gelap dan warna utama gelap.
"""
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'c5e7f9a1b3d5'
down_revision: str | Sequence[str] | None = 'b4d6f8a0c2e3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
# Kolom baru beserta kolom asal nilainya untuk toko yang sudah ada.
CHROME_SOURCES = {"chrome": "primary", "on_chrome": "on_primary"}
# Sama dengan bawaan color_primary dan color_on_primary (palet netral paket Standar di f3b5d7a9c1e4).
NEUTRAL_CHROME = {"chrome": "#1f2937", "on_chrome": "#ffffff"}
COLOR_PATTERN = "^#[0-9a-f]{6}$"


def _rendered() -> tuple[str, dict[str, str]] | None:
    try:
        from app.core import brand
    except ImportError:
        return None
    colors = {key: brand.COLORS[key].lower() for key in CHROME_SOURCES if key in brand.COLORS}
    return (brand.SLUG, colors) if len(colors) == len(CHROME_SOURCES) else None


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    conn = op.get_bind()
    for key in CHROME_SOURCES:
        op.execute(f"ALTER TABLE stores ADD COLUMN IF NOT EXISTS color_{key} TEXT")

    rendered = _rendered()
    if rendered is not None:
        conn.execute(
            text("UPDATE stores SET color_chrome = :chrome, color_on_chrome = :on_chrome WHERE color_chrome IS NULL AND slug = :slug"),
            {**rendered[1], "slug": rendered[0]},
        )
    conn.execute(text("UPDATE stores SET color_chrome = color_primary, color_on_chrome = color_on_primary WHERE color_chrome IS NULL"))

    for key in CHROME_SOURCES:
        op.execute(f"ALTER TABLE stores ALTER COLUMN color_{key} SET DEFAULT '{NEUTRAL_CHROME[key]}'")
        op.execute(f"ALTER TABLE stores ALTER COLUMN color_{key} SET NOT NULL")
        check = f"check_stores_color_{key}_format"
        op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {check}")
        op.execute(f"ALTER TABLE stores ADD CONSTRAINT {check} CHECK (color_{key} ~ '{COLOR_PATTERN}') NOT VALID")
        op.execute(f"ALTER TABLE stores VALIDATE CONSTRAINT {check}")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for key in CHROME_SOURCES:
        op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS check_stores_color_{key}_format")
        op.execute(f"ALTER TABLE stores DROP COLUMN IF EXISTS color_{key}")
