package id.kongstudio.cafe

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.lifecycle.compose.LifecycleResumeEffect
import coil3.ImageLoader
import coil3.SingletonImageLoader
import coil3.compose.LocalPlatformContext
import coil3.compose.setSingletonImageLoaderFactory
import coil3.network.ktor3.KtorNetworkFetcherFactory
import id.kongstudio.cafe.core.network.ApiConfig
import id.kongstudio.cafe.core.network.ImageAccess
import id.kongstudio.cafe.core.network.createImageClient
import id.kongstudio.cafe.core.network.createApiClient
import id.kongstudio.cafe.feature.about.appVersionName
import id.kongstudio.cafe.feature.auth.login.KtorLoginRepository
import id.kongstudio.cafe.feature.auth.login.LoginRoute
import id.kongstudio.cafe.feature.auth.session.ColorMode
import id.kongstudio.cafe.feature.auth.session.LoginSession
import id.kongstudio.cafe.feature.auth.session.SessionRevoker
import id.kongstudio.cafe.feature.auth.session.SessionStore
import id.kongstudio.cafe.feature.devicesetup.DeviceCredential
import id.kongstudio.cafe.feature.devicesetup.DeviceLayout
import id.kongstudio.cafe.feature.devicesetup.DeviceModeStore
import id.kongstudio.cafe.feature.devicesetup.DeviceUnpairedGate
import id.kongstudio.cafe.feature.devicesetup.DeviceResult
import id.kongstudio.cafe.feature.demo.DemoEntryRepository
import id.kongstudio.cafe.feature.devicesetup.DevicePairingResult
import id.kongstudio.cafe.feature.devicesetup.KtorDevicePairingRepository
import id.kongstudio.cafe.feature.home.HomeRoute
import id.kongstudio.cafe.feature.location.DeviceLocation
import id.kongstudio.cafe.feature.network.NetworkMonitor
import id.kongstudio.cafe.feature.operational.OperationalRoute
import id.kongstudio.cafe.feature.permission.DevicePermissions
import id.kongstudio.cafe.feature.permission.PermissionGateRoute
import id.kongstudio.cafe.feature.permission.PermissionPurpose
import id.kongstudio.cafe.feature.printer.ThermalPrinters
import id.kongstudio.cafe.feature.storebrand.LocalStoreName
import id.kongstudio.cafe.feature.storebrand.StoreBrand
import id.kongstudio.cafe.feature.update.AppUpdate
import id.kongstudio.cafe.feature.update.UpdateGate
import id.kongstudio.cafe.feature.demo.DemoMode
import id.kongstudio.cafe.offline.OfflineStore
import id.kongstudio.cafe.ui.component.splashscreen.SplashScreen
import id.kongstudio.cafe.ui.theme.AppTheme
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

// Jawaban tanpa token yang terbaca tetap menampilkan gerbang untuk perangkat yang sedang dipakai.
private const val UnknownToken = "?"

@Composable
fun App(
    sessionStore: SessionStore,
    permissions: DevicePermissions,
    deviceModeStore: DeviceModeStore,
    offlineStore: OfflineStore,
    location: DeviceLocation,
    printers: ThermalPrinters,
    network: NetworkMonitor,
) {
    // Pilihan tampilan perangkat dari web admin: dibaca dari simpanan saat app dibuka, lalu diperbarui dari header setiap jawaban server.
    val layout = remember { DeviceLayout() }
    val layoutScope = rememberCoroutineScope()
    LaunchedEffect(Unit) { deviceModeStore.layout()?.let(layout::observe) }
    val formFactor by layout.formFactor.collectAsState()
    // Sesi dipegang di luar tema, karena mode tampilan tema mengikuti pilihan akun yang sedang masuk.
    var session by remember { mutableStateOf<LoginSession?>(null) }

    AppTheme(formFactor = formFactor, darkMode = session?.user?.colorMode == ColorMode.Dark) {
        var device by remember { mutableStateOf<DeviceCredential?>(null) }
        var restored by remember { mutableStateOf(false) }
        val scope = rememberCoroutineScope()
        val current = session
        val installed = appVersionName()
        val update = remember { AppUpdate(installed) }
        val storeBrand = remember { StoreBrand() }
        val shownStoreName by storeBrand.name.collectAsState()
        val demo = remember { DemoMode() }
        // Token yang dinyatakan server tidak berlaku lagi; gerbang pasang ulang hanya tampil bila itu token yang sedang dipakai, supaya jawaban basi dari token lama tidak menutup perangkat yang baru dipasang.
        val unpaired = remember { MutableStateFlow<String?>(null) }
        val rejectedToken by unpaired.collectAsState()
        val client = remember {
            createApiClient(
                appVersion = installed,
                onUpgradeRequired = update::refused,
                onDemoMode = demo::observe,
                onDeviceLayout = { code ->
                    layout.observe(code)
                    layoutScope.launch { deviceModeStore.saveLayout(code) }
                },
                onDeviceUnpaired = { token -> unpaired.value = token ?: UnknownToken },
            )
        }
        // Perangkat yang dilepas kembali menebak tampilannya sendiri; simpanannya sudah dihapus bersama kredensial.
        LaunchedEffect(restored, device) { if (restored && device == null) layout.observe("") }
        val pairing = remember { KtorDevicePairingRepository(client, ApiConfig.V2_BASE_URL) }
        val demoEntry = remember { DemoEntryRepository(client, ApiConfig.V2_BASE_URL) }
        val revoker = remember { SessionRevoker(client, ApiConfig.V2_BASE_URL, sessionStore) }
        val revoke: (String) -> Unit = { token -> scope.launch { revoker.revoke(token) } }

        // Foto nota, absen, dan lampiran dibuka server hanya untuk yang berhak, jadi pemuat gambar ikut mengirim token pemakai yang sedang aktif.
        val imageAccess = remember { ImageAccess() }
        val platform = LocalPlatformContext.current
        setSingletonImageLoaderFactory { context ->
            ImageLoader.Builder(context)
                .components { add(KtorNetworkFetcherFactory(createImageClient(ApiConfig.V2_BASE_URL, imageAccess))) }
                .build()
        }
        val identity = device?.token ?: current?.accessToken
        imageAccess.use(identity)
        LaunchedEffect(identity) {
            // Gambar milik pemakai sebelumnya tidak tersisa di perangkat setelah keluar.
            if (identity == null) {
                val loader = SingletonImageLoader.get(platform)
                loader.memoryCache?.clear()
                loader.diskCache?.clear()
            }
        }

        LaunchedEffect(Unit) {
            session = sessionStore.load()
            device = deviceModeStore.load()
            restored = true
            // Memuat sesi bisa mengantrekan token dari sesi usang, yang belum tertangkap pengiriman pertama aliran online.
            revoker.flush()
        }
        LaunchedEffect(Unit) {
            network.online.collect { online -> if (online) revoker.flush() }
        }
        // Versi minimum dan nama toko dibaca saat aplikasi dibuka dan kembali ke layar; tanpa polling.
        LifecycleResumeEffect(update, storeBrand) {
            val check = scope.launch { update.check(client, ApiConfig.V2_BASE_URL) }
            val brand = scope.launch { storeBrand.check(client, ApiConfig.V2_BASE_URL) }
            onPauseOrDispose {
                check.cancel()
                brand.cancel()
            }
        }
        // Penolakan 426 belum membawa versi minimum dan alamat unduhan, jadi keduanya dibaca sekali sesudahnya.
        LaunchedEffect(update) {
            update.state.map { it.required && it.minimum == null }.distinctUntilChanged().collect { missing ->
                if (missing) update.check(client, ApiConfig.V2_BASE_URL)
            }
        }

        CompositionLocalProvider(LocalStoreName provides shownStoreName) {
            SplashScreen(ready = restored) {
                if (device != null) {
                    PermissionGateRoute(permissions, PermissionPurpose.Operational) {
                        // Token baru dari kode pasang membangun ulang halaman operasional, supaya tidak ada layar yang masih memegang token lama.
                        key(device!!.token) {
                            OperationalRoute(
                                credential = device!!,
                                client = client,
                                store = deviceModeStore,
                                offlineStore = offlineStore,
                                printers = printers,
                                network = network,
                                revoke = revoke,
                                onReleased = {
                                    device = null
                                    unpaired.value = null
                                    scope.launch { deviceModeStore.clear() }
                                },
                                onUserExpired = {
                                    scope.launch { device = deviceModeStore.load() }
                                },
                                onSessionOpen = update::sessionOpen,
                                demo = demo,
                            )
                        }
                        val held = device
                        val showUnpaired = rejectedToken != null && held != null &&
                            (rejectedToken == UnknownToken || rejectedToken == held.token || rejectedToken == held.userToken)
                        if (showUnpaired && held.demo) {
                            // Perangkat demo yang ditolak berarti demo sudah dimatikan: kembali ke layar masuk, bukan meminta kode pasang.
                            LaunchedEffect(held.token) {
                                deviceModeStore.clear()
                                unpaired.value = null
                                device = null
                            }
                        } else if (showUnpaired) {
                            DeviceUnpairedGate(
                                onRepair = { code ->
                                    val result = pairing.pair(code, deviceModeStore.deviceInfo())
                                    if (result is DevicePairingResult.Paired) {
                                        val previous = device
                                        // Kode milik perangkat yang sama mempertahankan akun yang sedang masuk; perangkat lain mulai dari QR.
                                        val sameDevice = previous != null && previous.id == result.credential.id
                                        val renewed = DeviceCredential(
                                            id = result.credential.id,
                                            token = result.credential.token,
                                            name = result.credential.name,
                                            section = result.credential.section,
                                            linked = sameDevice && previous.linked,
                                            userName = previous?.userName.takeIf { sameDevice },
                                            userToken = previous?.userToken.takeIf { sameDevice },
                                        )
                                        deviceModeStore.save(renewed, code)
                                        device = renewed
                                        unpaired.value = null
                                    }
                                    result
                                },
                                onRetry = { unpaired.value = null },
                                permissions = permissions,
                            )
                        }
                    }
                } else if (current == null) {
                    LoginRoute(
                        repository = remember { KtorLoginRepository(client, ApiConfig.V2_BASE_URL) },
                        onLoggedIn = {
                            session = it
                            scope.launch { sessionStore.save(it) }
                        },
                        onRegisterDevice = { code ->
                            val result = pairing.pair(code, deviceModeStore.deviceInfo())
                            if (result is DevicePairingResult.Paired) {
                                deviceModeStore.save(result.credential, code)
                                device = result.credential
                            }
                            result
                        },
                        permissions = permissions,
                        demoRepository = demoEntry,
                        onDemoOperational = {
                            when (val entered = demoEntry.operational(deviceModeStore.deviceInfo())) {
                                is DeviceResult.Ok -> {
                                    // Tanpa kode pasang: perangkat demo dilepas tanpa kode dan hilang bersama data demo.
                                    deviceModeStore.save(entered.value, "")
                                    device = entered.value
                                    null
                                }
                                is DeviceResult.Failed -> entered.failure
                            }
                        },
                        onDemoEmployee = {
                            when (val entered = demoEntry.employee()) {
                                is DeviceResult.Ok -> {
                                    sessionStore.save(entered.value)
                                    session = entered.value
                                    null
                                }
                                is DeviceResult.Failed -> entered.failure
                            }
                        },
                    )
                } else {
                    PermissionGateRoute(permissions, PermissionPurpose.Attendance) {
                        HomeRoute(
                            session = current,
                            client = client,
                            location = location,
                            network = network,
                            onLogout = {
                                session = null
                                scope.launch { sessionStore.clear() }
                                revoke(current.accessToken)
                            },
                            onColorModeChange = { mode ->
                                // Dibaca dari sesi terbaru, karena pilihan yang ditolak server dikembalikan setelah permintaan selesai.
                                session?.takeIf { it.accessToken == current.accessToken }?.let { latest ->
                                    val changed = latest.copy(user = latest.user.copy(colorMode = mode))
                                    session = changed
                                    scope.launch { sessionStore.save(changed) }
                                }
                            },
                        )
                    }
                }
            }
            UpdateGate(update)
        }
    }
}
