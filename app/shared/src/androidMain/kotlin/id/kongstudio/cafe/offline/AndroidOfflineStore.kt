package id.kongstudio.cafe.offline

import android.content.Context
import app.cash.sqldelight.driver.android.AndroidSqliteDriver
import id.kongstudio.cafe.offline.db.OfflineDatabase

private const val DatabaseName = "offline.db"

/** Satu penyimpanan lokal per aplikasi; berkas basis datanya hidup di folder privat aplikasi dan dinaikkan versinya lewat [OfflineMigrations]. */
fun createOfflineStore(context: Context): OfflineStore =
    OfflineStore(
        AndroidSqliteDriver(
            schema = OfflineDatabase.Schema,
            context = context.applicationContext,
            name = DatabaseName,
            callback = AndroidSqliteDriver.Callback(OfflineDatabase.Schema, *OfflineMigrations),
        ),
    )
