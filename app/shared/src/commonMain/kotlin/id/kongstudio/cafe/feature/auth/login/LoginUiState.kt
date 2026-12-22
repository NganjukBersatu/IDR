package id.kongstudio.cafe.feature.auth.login

import id.kongstudio.cafe.core.text.UiText

data class LoginUiState(
    val username: String = "",
    val password: String = "",
    val submitting: Boolean = false,
    val error: UiText? = null,
) {
    /** Isian lengkap; tombol tetap aktif, dan isian kosong dijawab dengan pesan, bukan tombol mati. */
    val filled: Boolean
        get() = username.isNotBlank() && password.isNotBlank()
}
