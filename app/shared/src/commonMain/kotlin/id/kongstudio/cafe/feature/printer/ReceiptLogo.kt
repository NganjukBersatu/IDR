package id.kongstudio.cafe.feature.printer

import id.kongstudio.cafe.resources.Res
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

private const val Esc = 0x1B
private const val Gs = 0x1D
private const val Fs = 0x1C
private const val LineFeed = 0x0A
private const val AlignCenter = 1
private const val StoredImageNumber = 1
private const val NormalScale = 0
private const val SideDots = 200
private const val SideBytes = SideDots / 8
private const val BandRows = 24
// FS q menghitung tinggi gambar tersimpan per 8 titik.
private const val RowUnit = 8
private const val BitsPerByte = 8
private const val HighBit = 0x80
private const val FnvOffset = 0x811C9DC5.toInt()
private const val FnvPrime = 0x01000193

/** Satu logo struk siap kirim: [full] raster lengkap per struk, [define] perintah FS q yang menyimpannya ke memori printer, dan [id] sidik isinya. */
class ReceiptLogoImage internal constructor(val full: ByteArray, val define: ByteArray) {
    /** Sama untuk gambar yang sama, sehingga printer yang sudah menyimpan logo ini tidak perlu dikirimi raster lengkap. */
    val id: Int = fingerprint(full)
}

/** Logo kepala struk selebar 200 titik dengan tinggi setinggi gambar (kelipatan 8, maksimal 200): logo unggahan cabang dari server, atau logo bawaan aplikasi bila cabang belum mengunggah. */
object ReceiptLogo {
    private const val FullPath = "files/receipt/logo-struk-200.bin"
    private const val DefinePath = "files/receipt/logo-struk-200-nv.bin"

    private val lock = Mutex()
    private var builtIn: ReceiptLogoImage? = null

    suspend fun builtIn(): ReceiptLogoImage? = lock.withLock {
        builtIn ?: runCatching { ReceiptLogoImage(Res.readBytes(FullPath), Res.readBytes(DefinePath)) }.getOrNull()?.also { builtIn = it }
    }

    /** Logo dari titik per baris (25 byte per baris, bit tertinggi di kiri) seperti dikirim server; null bila ukurannya tidak sah. */
    fun fromRows(rows: ByteArray): ReceiptLogoImage? {
        val height = rows.size / SideBytes
        val valid = rows.size % SideBytes == 0 && height in RowUnit..SideDots && height % RowUnit == 0
        return if (valid) ReceiptLogoImage(fullOf(rows, height), defineOf(rows, height)) else null
    }

    /** Rata tengah, cetak gambar tersimpan nomor 1 (FS p), lalu baris baru. */
    val stored: ByteArray = byteArrayOf(
        Esc.toByte(), 'a'.code.toByte(), AlignCenter.toByte(),
        Fs.toByte(), 'p'.code.toByte(), StoredImageNumber.toByte(), NormalScale.toByte(),
        LineFeed.toByte(),
    )

    /** Logo [logo] untuk satu struk pada [printer]: tidak ada bila dimatikan, yang tersimpan bila sidiknya cocok, selain itu raster lengkap. */
    fun forPrinter(printer: PairedPrinter, logo: ReceiptLogoImage?): ByteArray? = when {
        logo == null || printer.logoOff -> null
        printer.logoVersion == logo.id -> stored
        else -> logo.full
    }

    /** Rata tengah, raster GS v 0 per pita 24 baris, lalu baris baru; sama dengan app/scripts/receipt_logo.py. */
    private fun fullOf(rows: ByteArray, height: Int): ByteArray {
        val out = ArrayList<Byte>(rows.size + height)
        out += listOf(Esc, 'a'.code, AlignCenter).map { it.toByte() }
        for (start in 0 until height step BandRows) {
            val band = minOf(BandRows, height - start)
            out += listOf(Gs, 'v'.code, '0'.code, 0, SideBytes, 0, band, 0).map { it.toByte() }
            for (index in start * SideBytes until (start + band) * SideBytes) out += rows[index]
        }
        out += LineFeed.toByte()
        return out.toByteArray()
    }

    /** FS q gambar nomor 1 dengan data kolom demi kolom: setiap kolom [height] titik dari atas ke bawah, 8 titik per byte. */
    private fun defineOf(rows: ByteArray, height: Int): ByteArray {
        val columnBytes = height / RowUnit
        val header = listOf(Fs, 'q'.code, StoredImageNumber, SideBytes, 0, columnBytes, 0).map { it.toByte() }.toByteArray()
        val columns = ByteArray(SideDots * columnBytes)
        for (x in 0 until SideDots) {
            val mask = HighBit ushr (x % BitsPerByte)
            for (y in 0 until height) {
                if (rows[y * SideBytes + x / BitsPerByte].toInt() and mask == 0) continue
                val target = x * columnBytes + y / BitsPerByte
                columns[target] = (columns[target].toInt() or (HighBit ushr (y % BitsPerByte))).toByte()
            }
        }
        return header + columns
    }
}

/** FNV-1a 32 bit: cukup untuk membedakan logo, bukan pengaman. */
private fun fingerprint(bytes: ByteArray): Int {
    var hash = FnvOffset
    for (byte in bytes) hash = (hash xor (byte.toInt() and 0xFF)) * FnvPrime
    return hash
}
