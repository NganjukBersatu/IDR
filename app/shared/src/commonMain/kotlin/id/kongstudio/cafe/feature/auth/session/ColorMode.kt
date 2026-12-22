package id.kongstudio.cafe.feature.auth.session

import kotlinx.serialization.Serializable

/** Mode tampilan pilihan akun; terang adalah bawaan, dan gelap hanya berlaku bila klien punya palet gelap. */
@Serializable
enum class ColorMode(val key: String) {
    Light("light"),
    Dark("dark");

    companion object {
        /** Nilai apa pun selain "dark" dibaca sebagai terang, sama dengan web dan PWA. */
        fun of(key: String?): ColorMode = if (key == Dark.key) Dark else Light
    }
}
