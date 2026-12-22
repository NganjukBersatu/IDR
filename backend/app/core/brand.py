"""Identitas merek klien ini: satu-satunya tempat nama dan warna merek ditulis di backend."""
NAME = "IDR"
SLUG = "idr"
# Awalan __Host- membuat peramban hanya menerima cookie ini lewat https, untuk host ini saja, dengan Path=/ dan tanpa Domain.
SESSION_COOKIE = f"__Host-{SLUG}_session"
JWT_ISSUER = f"{SLUG}-backend"
JWT_AUDIENCE = f"{SLUG}-api"
# Warna halaman error mandiri, yang dikirim tanpa berkas gaya web.
PAGE_COLORS = {"ink": "#1E1C10", "muted": "#4B4732", "primary": "#FEE403", "primary_deep": "#EED500", "page": "#FFF9EA"}
# Merek awal toko pertama, diisi migrasi f3b5d7a9c1e4 ke tabel stores; setelah itu merek dibaca dari stores, bukan dari sini.
SHORT_NAME = "IDR"
STOREFRONT_CAPTION = "IDR Integrated Digital Retail"
COLORS = {
    "primary": "#FEE403",
    "primary_deep": "#EED500",
    "accent": "#EAE3C5",
    "accent_deep": "#635F48",
    "accent_soft": "#F9F1D3",
    "accent_line": "#CEC7AB",
    "soft": "#FFF9EA",
    "surface": "#FFFFFF",
    "tint": "#EEE8D4",
    "line": "#CEC7AB",
    "page": "#FAF3E0",
    "on_primary": "#1E1C10",
    "ink": "#1E1C10",
    "ink_soft": "#F4EEDA",
    "ink_line": "#CEC7AB",
    "muted": "#4B4732",
    "chrome": "#FEE403",
    "on_chrome": "#1E1C10",
}
# Palet mode gelap toko pertama (pilihan per pengguna); None bila klien tanpa mode gelap. Diisi migrasi b4d6f8a0c2e3 ke stores.dark_color_*.
DARK_COLORS: dict[str, str] | None = {
    "primary": "#FEE403",
    "primary_deep": "#EED500",
    "accent": "#4B4732",
    "accent_deep": "#CEC7AB",
    "accent_soft": "#34311D",
    "accent_line": "#635F48",
    "soft": "#151308",
    "surface": "#222014",
    "tint": "#2D2A1D",
    "line": "#4B4732",
    "page": "#151308",
    "on_primary": "#1E1C10",
    "ink": "#E9E2CF",
    "ink_soft": "#2D2A1D",
    "ink_line": "#7D775F",
    "muted": "#CEC7AB",
}
