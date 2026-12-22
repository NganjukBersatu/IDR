package id.kongstudio.cafe.feature.tabletsettings

import id.kongstudio.cafe.core.time.ServerClock
import id.kongstudio.cafe.offline.OfflineStore
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

private const val On = "on"
private const val Off = "off"

/** Saklar milik tablet ini: disimpan di tablet, tidak lewat server, dan bernilai [default] sampai kasir mengubahnya. */
internal class DeviceSwitch(private val store: OfflineStore, private val key: String, private val default: Boolean) {
    private val state = MutableStateFlow(default)
    val enabled: StateFlow<Boolean> = state

    suspend fun load() {
        val saved = runCatching { store.getCache(key)?.body }.getOrNull()
        state.value = when (saved) {
            On -> true
            Off -> false
            else -> default
        }
    }

    suspend fun set(enabled: Boolean) {
        state.value = enabled
        // Gagal menyimpan berarti pilihan hilang saat aplikasi dibuka ulang; selama terbuka tetap mengikuti pilihan.
        runCatching { store.putCache(key, if (enabled) On else Off, ServerClock.nowEpochSeconds()) }
    }
}
