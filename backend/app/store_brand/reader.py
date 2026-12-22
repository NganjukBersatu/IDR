"""Merek toko konteks permintaan, dalam bentuk kontrak yang dibaca parseBrand di web admin dan PWA."""
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.settings import settings

# Palet yang disimpan untuk mode gelap; bingkai gelap tidak disimpan, tetapi diturunkan di dark_palette.
DARK_COLOR_KEYS = (
    "primary", "primary_deep", "accent", "accent_deep", "accent_soft", "accent_line", "soft", "surface", "tint", "line", "page",
    "on_primary", "ink", "ink_soft", "ink_line", "muted",
)
COLOR_KEYS = (*DARK_COLOR_KEYS, "chrome", "on_chrome")
BRAND = text(
    "SELECT name, short_name, slug, storefront_caption, logo_key, icon_key, storefront_key, "
    + ", ".join(f"color_{key}" for key in COLOR_KEYS)
    + ", "
    + ", ".join(f"dark_color_{key}" for key in DARK_COLOR_KEYS)
    + " FROM stores WHERE id = :store"
)


class BrandColors(BaseModel):
    primary: str
    primary_deep: str
    accent: str
    accent_deep: str
    accent_soft: str
    accent_line: str
    soft: str
    surface: str
    tint: str
    line: str
    page: str
    on_primary: str
    ink: str
    ink_soft: str
    ink_line: str
    muted: str
    chrome: str
    on_chrome: str


class BrandOut(BaseModel):
    name: str
    short_name: str
    slug: str
    storefront_caption: str
    colors: BrandColors
    # Palet mode gelap, atau null bila toko tidak menyediakannya (pilihan mode disembunyikan di klien).
    dark_colors: BrandColors | None
    logo_url: str | None
    icon_url: str | None
    storefront_url: str | None


def _asset_url(key: str | None) -> str | None:
    """Kunci objek sudah dibatasi CHECK di stores ke karakter aman URL, jadi cukup digabung dengan asal publiknya."""
    if key is None or not settings.brand_asset_base_url:
        return None
    return f"{settings.brand_asset_base_url}/{key}"


def dark_palette(stored: dict[str, str]) -> dict[str, str]:
    """Mode gelap tidak punya bidang besar berwarna merek: bingkai memakai permukaan gelap dengan isi berwarna utama gelap."""
    return {**stored, "chrome": stored["surface"], "on_chrome": stored["primary"]}


def brand_of(db: Session, store_id: str) -> BrandOut | None:
    row = db.execute(BRAND, {"store": store_id}).mappings().first()
    if row is None:
        return None
    return BrandOut(
        name=row["name"],
        short_name=row["short_name"],
        slug=row["slug"],
        storefront_caption=row["storefront_caption"],
        colors=BrandColors(**{key: row[f"color_{key}"] for key in COLOR_KEYS}),
        # CHECK di stores menjamin palet gelap lengkap atau kosong semua, jadi cukup memeriksa satu kunci.
        dark_colors=BrandColors(**dark_palette({key: row[f"dark_color_{key}"] for key in DARK_COLOR_KEYS})) if row["dark_color_primary"] else None,
        logo_url=_asset_url(row["logo_key"]),
        icon_url=_asset_url(row["icon_key"]),
        storefront_url=_asset_url(row["storefront_key"]),
    )
