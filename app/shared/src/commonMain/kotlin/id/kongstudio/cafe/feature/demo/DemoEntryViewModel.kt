package id.kongstudio.cafe.feature.demo

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import id.kongstudio.cafe.core.failure.AppFailure
import id.kongstudio.cafe.feature.devicesetup.DeviceResult
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

private const val PollMillis = 1_500L
// Penyiapan demo di server biasanya selesai di bawah satu menit; batas ini mencegah lembar menunggu tanpa akhir (sekitar 4 menit).
private const val MaxPolls = 160

internal data class DemoEntryUiState(
    val percent: Int = 0,
    val ready: Boolean = false,
    val preparingFailed: Boolean = false,
    val failure: AppFailure? = null,
    val entering: Boolean = false,
)

/** Menyalakan demo bila belum menyala, menunggu sampai siap, lalu memasukkan perangkat ini sebagai perangkat operasional atau karyawan demo. */
internal class DemoEntryViewModel(private val repository: DemoEntryRepository) : ViewModel() {
    private val _state = MutableStateFlow(DemoEntryUiState())
    val state: StateFlow<DemoEntryUiState> = _state.asStateFlow()
    private var preparing: Job? = null

    fun prepare() {
        if (preparing?.isActive == true) return
        _state.value = DemoEntryUiState()
        preparing = viewModelScope.launch { waitUntilReady() }
    }

    /** [enter] mengembalikan galat bila gagal; bila berhasil App berpindah layar dan lembar ini hilang. */
    fun enter(enter: suspend () -> AppFailure?) {
        if (_state.value.entering || !_state.value.ready) return
        _state.update { it.copy(entering = true, failure = null) }
        viewModelScope.launch {
            val failure = enter()
            _state.update { it.copy(entering = false, failure = failure) }
        }
    }

    private suspend fun waitUntilReady() {
        var current = read(repository.status()) ?: return
        // Demo yang sedang disiapkan perangkat lain cukup ditunggu; yang belum ada atau gagal dimulai lagi.
        if (current.stage == DemoStatus.StageIdle || current.failed) {
            current = read(repository.start()) ?: return
        }
        repeat(MaxPolls) {
            if (current.ready) {
                _state.update { it.copy(ready = true, percent = FullPercent) }
                return
            }
            if (current.failed) {
                _state.update { it.copy(preparingFailed = true) }
                return
            }
            _state.update { it.copy(percent = current.percent) }
            delay(PollMillis)
            current = read(repository.status()) ?: return
        }
        _state.update { it.copy(preparingFailed = true) }
    }

    private fun read(result: DeviceResult<DemoStatus>): DemoStatus? = when (result) {
        is DeviceResult.Ok -> result.value
        is DeviceResult.Failed -> {
            _state.update { it.copy(failure = result.failure) }
            null
        }
    }

    private companion object {
        const val FullPercent = 100
    }
}
