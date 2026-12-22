package id.kongstudio.cafe.ui.theme.color

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.colorspace.ColorSpaces
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance

@Immutable
class AppColors(
    val background: Color,
    val surface: Color,
    val surfaceAccent: Color,
    /** Aksen merek untuk dekorasi dan bingkai di atas gambar; tanda kecil di atas permukaan memakai [accentDeep], dan aksen tidak pernah menjadi latar teks. */
    val accent: Color,
    /** Aksen pekat untuk tanda kecil di atas permukaan (bintang, segmen bar), supaya kontrasnya minimal 3:1 berapa pun warna aksen merek. */
    val accentDeep: Color,
    /** Latar aksen muda untuk wadah yang memuat teks atau ikon [content], supaya kontrasnya terjaga berapa pun warna aksen merek. */
    val accentSurface: Color,
    val outline: Color,
    /** Isian aksi (latar tombol, pil, segmen, tanggal terpilih) dengan isi [onPrimary]. */
    val primary: Color,
    val onPrimary: Color,
    /** Warna utama untuk teks, ikon, garis, dan indikator di atas permukaan: lightness OKLCH dibatasi supaya terbaca berapa pun warna utama merek, sama dengan --brand-primary-ink di web. */
    val primaryInk: Color,
    /** Tanda hias kecil (garis di bawah judul, batang judul bagian, cincin progres): warna utama yang diredupkan secukupnya, sama dengan --brand-mark di web. */
    val mark: Color,
    /** Pil butir navigasi yang sedang dibuka, dengan isi [navActiveText]; sama dengan --brand-nav-active di web. */
    val navActive: Color,
    val navActiveText: Color,
    /** Teks sekunder di atas wadah primary. */
    val onPrimaryMuted: Color,
    /** Latar lembut di atas wadah primary (avatar). */
    val onPrimarySubtle: Color,
    /** Bingkai besar (rail, hero, kepala halaman, layar penuh), warna merek tersendiri dari palet; tombol tetap [primary]. */
    val chrome: Color,
    /** Isi di atas [chrome]. */
    val onChrome: Color,
    /** Teks sekunder di atas [chrome]. */
    val onChromeMuted: Color,
    /** Latar lembut di atas [chrome] (avatar, jalur cincin). */
    val onChromeSubtle: Color,
    val content: Color,
    val contentMuted: Color,
    val divider: Color,
    /** Latar gelap di balik pratinjau layar penuh. */
    val scrim: Color,
    val selected: Color,
    val danger: Color,
    val dangerContainer: Color,
    val onDangerContainer: Color,
    val warning: Color,
    val warningContainer: Color,
    /** Isian padat status (tombol destruktif, label blok) memakai warna dasarnya dengan teks [onStatus]. */
    val dangerSolid: Color,
    val warningSolid: Color,
    /** Teks di atas isian padat status; putih tetap karena bukan warna merek. */
    val onStatus: Color,
    /** Kuning untuk hal yang belum lengkap diatur, seperti menu tanpa resep; dipakai solid dan teks di atasnya memakai content. */
    val caution: Color,
    /** Teks di atas [caution]; gelap tetap supaya terbaca di merek terang maupun gelap. */
    val onCaution: Color,
    val info: Color,
    val success: Color,
    /** Penanda kategori yang tidak bermakna status, misalnya warna tahap papan pesanan. */
    val violet: Color,
    val rose: Color,
    /** Seri grafik berurutan per mode, sama dengan --chart-1..8 di web: terpisah dari merek supaya seri tetap berbeda jelas di palet mana pun. */
    val chart: List<Color>,
    /** Opasitas kontrol yang dinonaktifkan. */
    val disabledAlpha: Float,
) {
    /** Isi yang terbaca di atas isian [fill] yang bukan warna merek (seri grafik, warna status, isian kalender): putih tetap atau gelap tetap, mana yang kontrasnya lebih tinggi. */
    fun contentOn(fill: Color): Color {
        val shade = fill.luminance()
        val withLight = (onStatus.luminance() + ContrastOffset) / (shade + ContrastOffset)
        val withDark = (shade + ContrastOffset) / (onCaution.luminance() + ContrastOffset)
        return if (withLight >= withDark) onStatus else onCaution
    }
}

/** Tambahan luminans pada rumus rasio kontras WCAG. */
private const val ContrastOffset = 0.05f

/** Palet seri grafik mode terang, sama dengan --chart-1..8 terang di app.css web: rona yang sama dipekatkan di OKLCH sampai minimal 3:1 di atas permukaan terang. */
private val ChartSeriesLight = listOf(
    Color(0xFF369D8D),
    Color(0xFFD77247),
    Color(0xFFAB8924),
    Color(0xFF779854),
    Color(0xFFC37888),
    Color(0xFF9486BD),
    Color(0xFF5594BA),
    Color(0xFFD9605A),
)

/** Palet seri grafik mode gelap, sama dengan --chart-1..8 gelap di app.css web. */
private val ChartSeriesDark = listOf(
    Color(0xFF4FB3A2),
    Color(0xFFE07A4F),
    Color(0xFFE3C062),
    Color(0xFF9DBF7A),
    Color(0xFFD98C9C),
    Color(0xFFA99BD4),
    Color(0xFF6FAFD6),
    Color(0xFFD9605A),
)

/** Dasar warna status, tetap di semua merek; yang dipakai tampilan adalah turunannya terhadap ink dan surface merek. */
private object StatusBase {
    val danger = Color(0xFFB91C1C)
    val warning = Color(0xFFA16207)
    val info = Color(0xFF1D4ED8)
    val success = Color(0xFF0F766E)
    val violet = Color(0xFF6D28D9)
    val rose = Color(0xFFBE185D)
}

private const val InkMaxLightnessLight = 0.50f
private const val InkMinLightnessDark = 0.70f
private const val MarkMaxLightnessLight = 0.78f
private const val NavActiveTextMinLightnessLight = 0.85f

/** Warna yang sama dengan lightness OKLab dibatasi ke [min]..[max]; rona dan kroma tidak berubah. */
private fun Color.withLightnessIn(min: Float, max: Float): Color {
    val lab = convert(ColorSpaces.Oklab)
    val lightness = lab.red.coerceIn(min, max)
    if (lightness == lab.red) return this
    return Color(lightness, lab.green, lab.blue, alpha, ColorSpaces.Oklab).convert(ColorSpaces.Srgb)
}

// lerp Compose dihitung di OKLab, sama dengan color-mix(in oklab) di web dan PWA.
private fun BrandPalette.statusText(base: Color): Color = lerp(ink, base, 0.45f)

private fun BrandPalette.statusContainer(base: Color): Color = lerp(surface, base, 0.10f)

/** Warna tampilan dari satu palet merek; mode terang dan gelap memakai rumus yang sama, sama dengan token web. */
private fun appColorsOf(brand: BrandPalette, chart: List<Color>, dark: Boolean): AppColors {
    return AppColors(
        background = brand.soft,
        surface = brand.surface,
        surfaceAccent = brand.tint,
        accent = brand.accent,
        accentDeep = brand.accentDeep,
        accentSurface = brand.accentSoft,
        outline = brand.line,
        primary = brand.primary,
        onPrimary = brand.onPrimary,
        primaryInk = if (dark) brand.primary.withLightnessIn(InkMinLightnessDark, 1f) else brand.primary.withLightnessIn(0f, InkMaxLightnessLight),
        mark = if (dark) brand.primary.withLightnessIn(InkMinLightnessDark, 1f) else brand.primary.withLightnessIn(0f, MarkMaxLightnessLight),
        navActive = brand.ink,
        navActiveText = if (dark) brand.surface else brand.primary.withLightnessIn(NavActiveTextMinLightnessLight, 1f),
        onPrimaryMuted = brand.onPrimary.copy(alpha = 0.851f),
        onPrimarySubtle = brand.onPrimary.copy(alpha = 0.141f),
        chrome = brand.chrome,
        onChrome = brand.onChrome,
        onChromeMuted = brand.onChrome.copy(alpha = 0.92f),
        onChromeSubtle = brand.onChrome.copy(alpha = 0.141f),
        content = brand.ink,
        contentMuted = brand.muted,
        divider = brand.line,
        // Lapisan gelap di atas foto dan kamera, sengaja tidak mengikuti merek.
        scrim = Color(0xE6000000),
        selected = brand.line.copy(alpha = 0.4f),
        danger = brand.statusText(StatusBase.danger),
        dangerContainer = brand.statusContainer(StatusBase.danger),
        onDangerContainer = brand.statusText(StatusBase.danger),
        warning = brand.statusText(StatusBase.warning),
        warningContainer = brand.statusContainer(StatusBase.warning),
        dangerSolid = StatusBase.danger,
        warningSolid = StatusBase.warning,
        onStatus = Color.White,
        caution = Color(0xFFFBBF24),
        onCaution = Color(0xFF1C1917),
        info = brand.statusText(StatusBase.info),
        success = brand.statusText(StatusBase.success),
        violet = brand.statusText(StatusBase.violet),
        rose = brand.statusText(StatusBase.rose),
        chart = chart,
        disabledAlpha = 0.5f,
    )
}

val LightAppColors = appColorsOf(BrandColors, ChartSeriesLight, dark = false)

/** Null bila klien ini tidak punya mode gelap; akun yang memilih gelap di klien itu tetap memakai [LightAppColors]. */
val DarkAppColors: AppColors? = BrandDarkColors?.let { palette -> appColorsOf(palette, ChartSeriesDark, dark = true) }
