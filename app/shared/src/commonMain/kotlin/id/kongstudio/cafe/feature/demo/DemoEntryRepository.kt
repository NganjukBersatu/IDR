package id.kongstudio.cafe.feature.demo

import id.kongstudio.cafe.feature.auth.login.TokenResponseDto
import id.kongstudio.cafe.feature.auth.session.LoginSession
import id.kongstudio.cafe.feature.devicesetup.DeviceCredential
import id.kongstudio.cafe.feature.devicesetup.DeviceInfo
import id.kongstudio.cafe.feature.devicesetup.DeviceResult
import id.kongstudio.cafe.feature.devicesetup.deviceCall
import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.request.setBody
import io.ktor.http.ContentType
import io.ktor.http.HttpMethod
import io.ktor.http.contentType
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

private const val DemoPath = "/v2/demo"

/** Tahap penyiapan demo dari server; [ready] berarti data demo sudah bisa dipakai perangkat ini. */
internal data class DemoStatus(val available: Boolean, val active: Boolean, val stage: String, val percent: Int) {
    val ready: Boolean get() = active && stage == StageReady
    val failed: Boolean get() = stage == StageFailed

    companion object {
        const val StageIdle = "idle"
        const val StageReady = "ready"
        const val StageFailed = "failed"
    }
}

/** Pintu masuk demo dari aplikasi; semua jalurnya publik seperti tombol demo di layar masuk web admin. */
internal class DemoEntryRepository(private val client: HttpClient, private val baseUrl: String) {

    suspend fun status(): DeviceResult<DemoStatus> =
        deviceCall(client, baseUrl, HttpMethod.Get, DemoPath, parse = { it.body<DemoStatusDto>().toModel() })

    suspend fun start(): DeviceResult<DemoStatus> =
        deviceCall(client, baseUrl, HttpMethod.Post, DemoPath, parse = { it.body<DemoStatusDto>().toModel() })

    /** Perangkat ini menjadi tablet kasir demo yang sudah dipegang kasir demo. */
    suspend fun operational(info: DeviceInfo): DeviceResult<DeviceCredential> = deviceCall(
        client = client,
        baseUrl = baseUrl,
        method = HttpMethod.Post,
        path = "$DemoPath/operational",
        configure = {
            contentType(ContentType.Application.Json)
            setBody(DemoDeviceDto(info.androidId, info.serial, info.brand, info.model))
        },
        parse = { response ->
            val dto = response.body<DemoOperationalDto>()
            DeviceCredential(dto.id, dto.token, dto.name, dto.section, linked = true, userName = dto.userName, userToken = dto.userToken, demo = true)
        },
    )

    /** Masuk aplikasi karyawan sebagai karyawan demo, dengan bentuk sesi yang sama seperti masuk biasa. */
    suspend fun employee(): DeviceResult<LoginSession> =
        deviceCall(client, baseUrl, HttpMethod.Post, "$DemoPath/employee", parse = { it.body<TokenResponseDto>().toSession() })
}

@Serializable
private class DemoStatusDto(val available: Boolean, val active: Boolean, val stage: String, val percent: Int) {
    fun toModel() = DemoStatus(available, active, stage, percent)
}

@Serializable
private class DemoDeviceDto(
    @SerialName("android_id") val androidId: String?,
    val serial: String?,
    val brand: String?,
    val model: String?,
)

@Serializable
private class DemoOperationalDto(
    val id: String,
    val token: String,
    val name: String,
    val section: String,
    @SerialName("user_name") val userName: String,
    @SerialName("user_token") val userToken: String,
)
