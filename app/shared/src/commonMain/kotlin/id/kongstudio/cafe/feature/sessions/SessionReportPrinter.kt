package id.kongstudio.cafe.feature.sessions

import id.kongstudio.cafe.feature.admin.PageRequest
import id.kongstudio.cafe.feature.devicesetup.DeviceResult

/** Mencetak laporan sesi yang sedang berjalan dari lembar Tutup sesi: sesi, metode bayar, dan menu terjual dibaca dari server lalu dikirim ke printer. */
internal class SessionReportPrinter(
    private val repository: SessionRepository,
    private val send: suspend (SessionItem, List<MethodTotal>, List<SoldItem>, Int) -> Boolean,
) {
    /** True bila laporan tercetak; false bila sesinya tidak terbaca, menu terjualnya gagal dibaca, atau printernya gagal. */
    suspend fun printRunning(): Boolean {
        val request = PageRequest(page = 0, query = "", filter = "", params = emptyMap())
        val sessions = (repository.list(request, size = SessionPageSize) as? DeviceResult.Ok)?.value?.items ?: return false
        val running = sessions.firstOrNull { it.open } ?: return false
        val methods = (repository.methods(running.id) as? DeviceResult.Ok)?.value.orEmpty()
        val sold = (repository.allSold(running.id) as? DeviceResult.Ok)?.value ?: return false
        return send(running, methods, sold.items, sold.omitted)
    }
}
