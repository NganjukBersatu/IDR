"""toko: merek setiap toko di tabel stores, dibaca web admin dan PWA per host (tahap 4)

Revision ID: f3b5d7a9c1e4
Revises: e2a4c6e8f0b3
Create Date: 2026-11-30 17:00:00.000000

Merek mengikuti kontrak yang dibaca parseBrand di web dan PWA, dengan batas yang sama dengan copier.yml. Gambar merek disimpan sebagai
kunci objek di bawah stores/<id toko>/brand/, bukan URL, supaya pergantian bucket atau CDN tidak membuat baris basi (aturan 15.1).
Toko pertama mendapat merek hasil render (app.core.brand) bila ada; toko lain dan deploy tanpa berkas itu mendapat palet netral bawaan.
"""
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'f3b5d7a9c1e4'
down_revision: str | Sequence[str] | None = 'e2a4c6e8f0b3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
COLOR_KEYS = (
    "primary", "primary_deep", "accent", "accent_deep", "accent_soft", "accent_line", "soft", "tint", "line", "page",
    "on_primary", "ink", "ink_soft", "ink_line", "muted",
)
# Palet bawaan paket Standar, sama dengan nilai bawaan copier.yml.
NEUTRAL_COLORS = {
    "primary": "#1f2937", "primary_deep": "#111827", "accent": "#9ca3af", "accent_deep": "#6b7280", "accent_soft": "#f3f4f6",
    "accent_line": "#e5e7eb", "soft": "#f9fafb", "tint": "#e5e7eb", "line": "#d1d5db", "page": "#f3f4f6", "on_primary": "#ffffff",
    "ink": "#111827", "ink_soft": "#f3f4f6", "ink_line": "#d1d5db", "muted": "#4b5563",
}
NEUTRAL_CAPTION = "Tampak depan toko"
IMAGE_KEYS = ("logo_key", "icon_key", "storefront_key")
NAME_PATTERN = "^[A-Za-z0-9][A-Za-z0-9 .-]{1,39}$"
SHORT_NAME_PATTERN = "^[A-Za-z0-9][A-Za-z0-9 .-]{0,11}$"
CAPTION_PATTERN = "^[A-Za-z0-9][A-Za-z0-9 .,-]{1,99}$"
COLOR_PATTERN = "^#[0-9a-f]{6}$"
IMAGE_NAME_PATTERN = "[a-z0-9][a-z0-9._-]{0,99}"
# Nama pendek bawaan diambil dari nama toko: hanya karakter yang diizinkan, paling banyak 12, atau "Toko" bila tidak tersisa apa pun.
NEUTRAL_SHORT_NAME = (
    "coalesce(nullif(rtrim(left(regexp_replace(regexp_replace(regexp_replace({name}, '[^A-Za-z0-9 .-]', '', 'g'), ' {{2,}}', ' ', 'g'), "
    "'^[^A-Za-z0-9]+', ''), 12)), ''), 'Toko')"
)
# Toko baru yang dibuat hanya dengan slug dan nama (operator, uji isolasi) langsung punya nama pendek; nilai yang diberikan tidak diubah.
SHORT_NAME_FUNCTION = f"""
CREATE OR REPLACE FUNCTION stores_fill_short_name() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.short_name IS NULL THEN
        NEW.short_name := {NEUTRAL_SHORT_NAME.format(name="NEW.name")};
    END IF;
    RETURN NEW;
END $$
"""
SHORT_NAME_TRIGGER = "CREATE TRIGGER stores_fill_short_name BEFORE INSERT ON stores FOR EACH ROW EXECUTE FUNCTION stores_fill_short_name()"


def _rendered() -> dict | None:
    try:
        from app.core import brand
    except ImportError:
        return None
    return {"slug": brand.SLUG, "short_name": brand.SHORT_NAME, "caption": brand.STOREFRONT_CAPTION, "colors": {k: v.lower() for k, v in brand.COLORS.items()}}


def _fill(conn, where: str, short_name_sql: str, caption: str, colors: dict[str, str], params: dict[str, str]) -> None:
    """Mengisi merek baris yang belum punya merek; baris yang sudah terisi tidak pernah ditimpa, jadi migrasi aman diulang."""
    assignments = ", ".join([f"short_name = {short_name_sql}", "storefront_caption = :caption", *(f"color_{key} = :color_{key}" for key in COLOR_KEYS)])
    values = {"caption": caption, **{f"color_{key}": colors[key] for key in COLOR_KEYS}, **params}
    conn.execute(text(f"UPDATE stores SET {assignments} WHERE short_name IS NULL AND {where}"), values)


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    conn = op.get_bind()
    columns = ["short_name", "storefront_caption", *(f"color_{key}" for key in COLOR_KEYS), *IMAGE_KEYS]
    for column in columns:
        op.execute(f"ALTER TABLE stores ADD COLUMN IF NOT EXISTS {column} TEXT")

    rendered = _rendered()
    if rendered is not None:
        _fill(conn, "slug = :slug", ":short", rendered["caption"], rendered["colors"], {"slug": rendered["slug"], "short": rendered["short_name"]})
    _fill(conn, "true", NEUTRAL_SHORT_NAME.format(name="name"), NEUTRAL_CAPTION, NEUTRAL_COLORS, {})

    # Toko baru tanpa merek memakai palet netral paket Standar sampai operator mengisinya.
    op.execute(f"ALTER TABLE stores ALTER COLUMN storefront_caption SET DEFAULT '{NEUTRAL_CAPTION}'")
    for key in COLOR_KEYS:
        op.execute(f"ALTER TABLE stores ALTER COLUMN color_{key} SET DEFAULT '{NEUTRAL_COLORS[key]}'")
    op.execute(SHORT_NAME_FUNCTION)
    op.execute("DROP TRIGGER IF EXISTS stores_fill_short_name ON stores")
    op.execute(SHORT_NAME_TRIGGER)

    for column in ("short_name", "storefront_caption", *(f"color_{key}" for key in COLOR_KEYS)):
        op.execute(f"ALTER TABLE stores ALTER COLUMN {column} SET NOT NULL")
    checks = {
        "check_stores_name_format": f"name ~ '{NAME_PATTERN}'",
        "check_stores_short_name_format": f"short_name ~ '{SHORT_NAME_PATTERN}'",
        "check_stores_storefront_caption_format": f"storefront_caption ~ '{CAPTION_PATTERN}'",
        **{f"check_stores_color_{key}_format": f"color_{key} ~ '{COLOR_PATTERN}'" for key in COLOR_KEYS},
        # Gambar hanya boleh berada di folder merek toko itu sendiri, supaya satu toko tidak bisa menunjuk berkas toko lain.
        **{f"check_stores_{key}_format": f"{key} ~ ('^stores/' || id || '/brand/{IMAGE_NAME_PATTERN}$')" for key in IMAGE_KEYS},
    }
    for name, condition in checks.items():
        op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {name}")
        op.execute(f"ALTER TABLE stores ADD CONSTRAINT {name} CHECK ({condition}) NOT VALID")
        op.execute(f"ALTER TABLE stores VALIDATE CONSTRAINT {name}")
    # Pola nama di atas sudah membatasi panjang 2 sampai 40, jadi pemeriksaan panjang lama tidak dibutuhkan lagi.
    op.execute("ALTER TABLE stores DROP CONSTRAINT IF EXISTS check_stores_name_length")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("ALTER TABLE stores DROP CONSTRAINT IF EXISTS check_stores_name_length")
    op.execute("ALTER TABLE stores ADD CONSTRAINT check_stores_name_length CHECK (char_length(name) BETWEEN 2 AND 40)")
    op.execute("ALTER TABLE stores DROP CONSTRAINT IF EXISTS check_stores_name_format")
    op.execute("DROP TRIGGER IF EXISTS stores_fill_short_name ON stores")
    op.execute("DROP FUNCTION IF EXISTS stores_fill_short_name()")
    for column in ("short_name", "storefront_caption", *(f"color_{key}" for key in COLOR_KEYS), *IMAGE_KEYS):
        op.execute(f"ALTER TABLE stores DROP COLUMN IF EXISTS {column}")
