package id.kongstudio.cafe.feature.printer

/** Kertas sempit menyisakan sekian kolom untuk kata walau lekukan barisnya dalam. */
private const val MinWordRoom = 8
private const val ContinuationIndent = 3
private val Whitespace = Regex("\\s+")

/** Salinan aturan lipat teks kasir web (`bungkusTeks` di frontend/src/lib/printer.ts) yang hanya diubah bersama versi web supaya cetakan keduanya tetap identik. */
fun wrapText(text: String, width: Int): List<String> {
    val result = ArrayList<String>()
    for (paragraph in text.split('\n')) {
        if (paragraph.length <= width) {
            result += paragraph
            continue
        }
        val indent = paragraph.takeWhile { it.isWhitespace() }.take((width - MinWordRoom).coerceAtLeast(0))
        val room = width - indent.length
        var line = ""
        for (whole in paragraph.split(Whitespace).filter { it.isNotEmpty() }) {
            var word = whole
            while (word.length > room) {
                if (line.isNotEmpty()) {
                    result += indent + line
                    line = ""
                }
                result += indent + word.take(room)
                word = word.drop(room)
            }
            when {
                line.isEmpty() -> line = word
                line.length + 1 + word.length <= room -> line += " $word"
                else -> {
                    result += indent + line
                    line = word
                }
            }
        }
        if (line.isNotEmpty()) result += indent + line
    }
    return result
}

/** Label kiri dan nilai rata kanan di baris pertama; label yang tidak muat dilipat ke baris di bawahnya, dijorokkan [ContinuationIndent] spasi supaya awal tiap baris data tetap terlihat. */
fun twoColumnsWrapped(left: String, right: String, width: Int): String {
    val room = (width - right.length - 1).coerceAtLeast(1)
    val longestWord = left.trim().split(Whitespace).maxOf { it.length }
    // Nilai yang terlalu panjang (misalnya tanggal di kertas 58 mm) membuat kata label terpotong per huruf, jadi label dan nilai dicetak bertumpuk.
    if (longestWord > room - ContinuationIndent) {
        val value = wrapText(right, width).map { it.padStart(width) }
        return (wrapText(left, width) + value).joinToString("\n")
    }
    val first = wrapText(left, room).firstOrNull().orEmpty()
    val head = first + " ".repeat((width - first.length - right.length).coerceAtLeast(1)) + right
    val rest = left.drop(first.length).trim()
    if (rest.isEmpty()) return head
    val indent = " ".repeat(ContinuationIndent)
    val tail = wrapText(rest, (room - ContinuationIndent).coerceAtLeast(1)).map { indent + it }
    return (listOf(head) + tail).joinToString("\n")
}
