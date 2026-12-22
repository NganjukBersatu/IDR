package id.kongstudio.cafe.ui.theme.systembar

import androidx.compose.runtime.Composable

/** Ikon bilah status dan navigasi sistem dibuat terang di atas latar gelap dan gelap di atas latar terang, supaya jam dan baterai tetap terbaca. */
@Composable
expect fun SystemBarIcons(darkBackground: Boolean)
