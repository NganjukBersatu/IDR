package id.kongstudio.cafe.ui.theme.color

import androidx.compose.ui.graphics.Color

/** Satu palet merek; warna tampilan app diturunkan dari sini lewat [appColorsOf]. */
internal class BrandPalette(
    val soft: Color,
    val surface: Color,
    val tint: Color,
    val accent: Color,
    val accentDeep: Color,
    val accentSoft: Color,
    val line: Color,
    val primary: Color,
    val onPrimary: Color,
    /** Latar bingkai besar dan isi di atasnya; mode gelap memakai permukaan dan warna utama gelap, sama dengan backend. */
    val chrome: Color,
    val onChrome: Color,
    val ink: Color,
    val muted: Color,
)

/** Warna merek klien ini untuk mode terang: satu-satunya tempat hex merek ditulis di app, diisi dari jawaban Copier. */
internal val BrandColors = BrandPalette(
    soft = Color(0xFFFFF9EA),
    surface = Color(0xFFFFFFFF),
    tint = Color(0xFFEEE8D4),
    accent = Color(0xFFEAE3C5),
    accentDeep = Color(0xFF635F48),
    accentSoft = Color(0xFFF9F1D3),
    line = Color(0xFFCEC7AB),
    primary = Color(0xFFFEE403),
    onPrimary = Color(0xFF1E1C10),
    chrome = Color(0xFFFEE403),
    onChrome = Color(0xFF1E1C10),
    ink = Color(0xFF1E1C10),
    muted = Color(0xFF4B4732),
)

/** Warna merek untuk mode gelap; null bila klien ini tidak punya mode gelap, sehingga pilihan mode tidak ditampilkan. */
internal val BrandDarkColors: BrandPalette? = BrandPalette(
    soft = Color(0xFF151308),
    surface = Color(0xFF222014),
    tint = Color(0xFF2D2A1D),
    accent = Color(0xFF4B4732),
    accentDeep = Color(0xFFCEC7AB),
    accentSoft = Color(0xFF34311D),
    line = Color(0xFF4B4732),
    primary = Color(0xFFFEE403),
    onPrimary = Color(0xFF1E1C10),
    chrome = Color(0xFF222014),
    onChrome = Color(0xFFFEE403),
    ink = Color(0xFFE9E2CF),
    muted = Color(0xFFCEC7AB),
)
