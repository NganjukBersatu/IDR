package id.kongstudio.cafe.feature.storebrand

import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import id.kongstudio.cafe.feature.admin.AdminJson
import id.kongstudio.cafe.feature.devicesetup.DeviceResult
import id.kongstudio.cafe.feature.devicesetup.deviceCall
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.shell_rail_subtitle
import io.ktor.client.HttpClient
import io.ktor.client.statement.bodyAsText
import io.ktor.http.HttpMethod
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.Serializable
import org.jetbrains.compose.resources.stringResource

private const val BrandPath = "/v2/brand"

@Serializable
private class StoreBrandDto(val name: String)

/** Nama toko yang sedang dilayani server ini, dibaca dari merek toko; satu APK bisa melayani toko mana pun yang alamatnya dipakai. */
internal class StoreBrand {
    private val _name = MutableStateFlow<String?>(null)
    val name: StateFlow<String?> = _name.asStateFlow()

    /** Gagal membaca membiarkan nama terakhir, sehingga koneksi buruk tidak mengosongkan nama yang sudah tampil. */
    suspend fun check(client: HttpClient, baseUrl: String) {
        val result = deviceCall(client, baseUrl, HttpMethod.Get, BrandPath) { response ->
            AdminJson.decodeFromString(StoreBrandDto.serializer(), response.bodyAsText())
        }
        val found = (result as? DeviceResult.Ok)?.value?.name?.trim()?.takeIf { it.isNotEmpty() } ?: return
        _name.value = found
    }
}

/** Nama toko dari [StoreBrand], atau null sebelum terbaca. */
internal val LocalStoreName = compositionLocalOf<String?> { null }

/** Nama toko untuk ditampilkan; sebelum merek toko terbaca dipakai nama dari build. */
// shortcut: nama tidak disimpan di perangkat, jadi saat dibuka tanpa jaringan tampil nama build; simpan bersama sesi bila APK satu-untuk-banyak-toko (Tahap 8) dibuat.
@Composable
internal fun storeName(): String = LocalStoreName.current ?: stringResource(Res.string.shell_rail_subtitle)
