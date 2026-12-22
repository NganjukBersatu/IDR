package id.kongstudio.cafe.offline

import app.cash.sqldelight.db.AfterVersion
import app.cash.sqldelight.db.QueryResult
import app.cash.sqldelight.db.SqlDriver

/** Langkah migrasi berkode untuk berkas basis data lokal yang dibuat versi app sebelumnya, dijalankan dalam transaksi pembaruan skema. */
internal val OfflineMigrations: Array<AfterVersion> = arrayOf(
    AfterVersion(1) { driver -> renameStaffColumn(driver) },
)

private const val PendingOrderTable = "PendingOrder"
private const val LegacyUserColumn = "staff_id"

// SQLite di minSdk 26 belum punya RENAME COLUMN, jadi tabel dibangun ulang dengan isi yang sama, termasuk pesanan yang belum terkirim.
private fun renameStaffColumn(driver: SqlDriver) {
    if (!hasColumn(driver, PendingOrderTable, LegacyUserColumn)) {
        return
    }
    driver.execute(
        identifier = null,
        sql = """
            CREATE TABLE PendingOrder_v2 (
                client_id TEXT NOT NULL PRIMARY KEY,
                user_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_epoch INTEGER NOT NULL,
                total INTEGER NOT NULL,
                item_count INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                attempts INTEGER NOT NULL DEFAULT 0,
                message TEXT
            )
        """.trimIndent(),
        parameters = 0,
    )
    driver.execute(
        identifier = null,
        sql = """
            INSERT INTO PendingOrder_v2 (client_id, user_id, payload, created_epoch, total, item_count, status, attempts, message)
            SELECT client_id, staff_id, payload, created_epoch, total, item_count, status, attempts, message FROM PendingOrder
        """.trimIndent(),
        parameters = 0,
    )
    driver.execute(identifier = null, sql = "DROP TABLE PendingOrder", parameters = 0)
    driver.execute(identifier = null, sql = "ALTER TABLE PendingOrder_v2 RENAME TO PendingOrder", parameters = 0)
}

private fun hasColumn(driver: SqlDriver, table: String, column: String): Boolean =
    driver.executeQuery(
        identifier = null,
        sql = "SELECT COUNT(*) FROM pragma_table_info(?) WHERE name = ?",
        mapper = { cursor -> QueryResult.Value(cursor.next().value && cursor.getLong(0) == 1L) },
        parameters = 2,
    ) {
        bindString(0, table)
        bindString(1, column)
    }.value
