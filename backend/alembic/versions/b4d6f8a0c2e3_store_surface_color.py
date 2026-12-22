"""toko dan akun: warna permukaan, palet mode gelap per toko, dan pilihan mode tampilan per akun

Revision ID: b4d6f8a0c2e3
Revises: a2c4e6f8b0d1
Create Date: 2026-11-30 23:30:00.000000

Permukaan (kartu, panel, dialog) menjadi bagian merek supaya palet apa pun tidak terkunci pada kartu putih; toko pertama mendapat nilai hasil
render (app.core.brand), toko lain putih seperti sebelumnya. Palet gelap (stores.dark_color_*) lengkap 16 warna atau kosong semua; kosong
berarti toko tanpa mode gelap. Setiap akun memilih modenya sendiri (users.color_mode), bawaannya terang.
Palet toko yang sudah berjalan diganti operator dengan scripts/manage_stores.py warna dan warna-gelap (tindakan recolor), keterangan foto toko
dengan manage_stores.py keterangan (recaption).
"""
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'b4d6f8a0c2e3'
down_revision: str | Sequence[str] | None = 'a2c4e6f8b0d1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
COLOR_KEYS = (
    "primary", "primary_deep", "accent", "accent_deep", "accent_soft", "accent_line", "soft", "surface", "tint", "line", "page",
    "on_primary", "ink", "ink_soft", "ink_line", "muted",
)
NEUTRAL_SURFACE = "#ffffff"
COLOR_PATTERN = "^#[0-9a-f]{6}$"
SURFACE_CHECK = "check_stores_color_surface_format"
DARK_COMPLETE_CHECK = "check_stores_dark_colors_complete"
MODE_CHECK = "check_users_color_mode_value"
ACTION_CHECK = "check_operator_events_action_value"
ACTIONS = ("create", "attach_host", "detach_host", "suspend", "activate")


def _action_check(actions: tuple[str, ...]) -> str:
    allowed = ", ".join(f"'{action}'" for action in actions)
    return f"ALTER TABLE operator_events ADD CONSTRAINT {ACTION_CHECK} CHECK (action IN ({allowed})) NOT VALID"


def _add_check(table: str, name: str, condition: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK ({condition}) NOT VALID")
    op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")


def _rendered() -> tuple[str, str, dict[str, str] | None] | None:
    try:
        from app.core import brand
    except ImportError:
        return None
    dark = getattr(brand, "DARK_COLORS", None)
    return brand.SLUG, brand.COLORS["surface"].lower(), {key: value.lower() for key, value in dark.items()} if dark else None


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    conn = op.get_bind()
    rendered = _rendered()

    op.execute("ALTER TABLE stores ADD COLUMN IF NOT EXISTS color_surface TEXT")
    if rendered is not None:
        conn.execute(text("UPDATE stores SET color_surface = :surface WHERE color_surface IS NULL AND slug = :slug"), {"slug": rendered[0], "surface": rendered[1]})
    conn.execute(text("UPDATE stores SET color_surface = :surface WHERE color_surface IS NULL"), {"surface": NEUTRAL_SURFACE})
    op.execute(f"ALTER TABLE stores ALTER COLUMN color_surface SET DEFAULT '{NEUTRAL_SURFACE}'")
    op.execute("ALTER TABLE stores ALTER COLUMN color_surface SET NOT NULL")
    _add_check("stores", SURFACE_CHECK, f"color_surface ~ '{COLOR_PATTERN}'")

    for key in COLOR_KEYS:
        op.execute(f"ALTER TABLE stores ADD COLUMN IF NOT EXISTS dark_color_{key} TEXT")
        _add_check("stores", f"check_stores_dark_color_{key}_format", f"dark_color_{key} ~ '{COLOR_PATTERN}'")
    if rendered is not None and rendered[2] is not None:
        assignments = ", ".join(f"dark_color_{key} = :{key}" for key in COLOR_KEYS)
        conn.execute(text(f"UPDATE stores SET {assignments} WHERE dark_color_primary IS NULL AND slug = :slug"), {**rendered[2], "slug": rendered[0]})
    filled = " AND ".join(f"dark_color_{key} IS NOT NULL" for key in COLOR_KEYS)
    empty = " AND ".join(f"dark_color_{key} IS NULL" for key in COLOR_KEYS)
    _add_check("stores", DARK_COMPLETE_CHECK, f"({filled}) OR ({empty})")

    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS color_mode TEXT NOT NULL DEFAULT 'light'")
    _add_check("users", MODE_CHECK, "color_mode IN ('light', 'dark')")

    op.execute(f"ALTER TABLE operator_events DROP CONSTRAINT IF EXISTS {ACTION_CHECK}")
    op.execute(_action_check((*ACTIONS, "recolor", "recaption")))
    op.execute(f"ALTER TABLE operator_events VALIDATE CONSTRAINT {ACTION_CHECK}")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute(f"ALTER TABLE operator_events DROP CONSTRAINT IF EXISTS {ACTION_CHECK}")
    # Catatan recolor dan recaption yang sudah ada tidak pernah dihapus, jadi batasan lama dipasang tanpa validasi ulang.
    op.execute(_action_check(ACTIONS))
    op.execute(f"ALTER TABLE users DROP CONSTRAINT IF EXISTS {MODE_CHECK}")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS color_mode")
    op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {DARK_COMPLETE_CHECK}")
    for key in COLOR_KEYS:
        op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS check_stores_dark_color_{key}_format")
        op.execute(f"ALTER TABLE stores DROP COLUMN IF EXISTS dark_color_{key}")
    op.execute(f"ALTER TABLE stores DROP CONSTRAINT IF EXISTS {SURFACE_CHECK}")
    op.execute("ALTER TABLE stores DROP COLUMN IF EXISTS color_surface")
