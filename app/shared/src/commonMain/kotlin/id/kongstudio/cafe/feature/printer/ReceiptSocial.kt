package id.kongstudio.cafe.feature.printer

import id.kongstudio.cafe.resources.Res

private const val Esc = 0x1B
private const val Gs = 0x1D
private const val AlignCenter = 1
private const val BitsPerByte = 8
private const val NarrowDots = 384
private const val WideDots = 576
private const val AccountsPerRow = 2

/** Tinggi satu baris akun dalam titik; dipakai penggambar di tiap platform dan perintah cetaknya. */
const val SocialRowDots = 26

/** Satu akun media sosial cabang: [platform] seperti instagram atau tiktok, dan [handle] sebagaimana diisi di web. */
internal class SocialAccount(val platform: String, val handle: String)

/** Isi satu sel baris akun: [icon] 20 baris x 3 byte (bit tertinggi di kiri) atau null bila platform tidak dikenal, lalu [text]. */
class SocialCell(val icon: ByteArray?, val text: String)

/** Titik satu baris akun selebar [widthDots], hitam putih, masing-masing [SocialRowDots] baris; satu sel dipusatkan, dua sel rata kiri di kolomnya. */
internal expect fun renderSocialRow(widthDots: Int, cells: List<SocialCell>): ByteArray

/** Akun media sosial di kepala struk: ikon dan nama akun digambar sebagai gambar, dua akun per baris dan akun ganjil terakhir di tengah. */
internal object ReceiptSocial {
    suspend fun bytes(accounts: List<SocialAccount>, paper: PaperSize): ByteArray? {
        val cells = accounts.mapNotNull { cellOf(it) }
        if (cells.isEmpty()) return null
        val width = if (paper == PaperSize.Mm80) WideDots else NarrowDots
        val out = ArrayList<Byte>()
        out += listOf(Esc, 'a'.code, AlignCenter).map { it.toByte() }
        cells.chunked(AccountsPerRow).forEach { row ->
            val bytesPerRow = width / BitsPerByte
            out += listOf(Gs, 'v'.code, '0'.code, 0, bytesPerRow, 0, SocialRowDots, 0).map { it.toByte() }
            out += renderSocialRow(width, row).toList()
        }
        return out.toByteArray()
    }

    /** Tanda "@" dibuang karena ikon sudah menunjukkan platformnya; akun yang kosong sesudahnya tidak dicetak. */
    private suspend fun cellOf(account: SocialAccount): SocialCell? {
        val text = account.handle.trim().trimStart('@').trim()
        if (text.isEmpty()) return null
        val icon = runCatching { Res.readBytes("files/receipt/social-${account.platform}.bin") }.getOrNull()
        return SocialCell(icon, text)
    }
}
