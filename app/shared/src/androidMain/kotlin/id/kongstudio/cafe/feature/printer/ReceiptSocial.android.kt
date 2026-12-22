package id.kongstudio.cafe.feature.printer

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface

private const val IconDots = 20
private const val IconRowBytes = 3
private const val BitsPerByte = 8
private const val TextDots = 16f
private const val IconGap = 5
private const val ColumnPadding = 14
private const val DarkLimit = 140
private const val Ellipsis = "…"

internal actual fun renderSocialRow(widthDots: Int, cells: List<SocialCell>): ByteArray {
    val bitmap = Bitmap.createBitmap(widthDots, SocialRowDots, Bitmap.Config.ARGB_8888)
    try {
        val canvas = Canvas(bitmap)
        canvas.drawColor(Color.WHITE)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.BLACK
            textSize = TextDots
            typeface = Typeface.DEFAULT_BOLD
        }
        val column = widthDots / 2
        cells.forEachIndexed { index, cell ->
            val area = if (cells.size == 1) widthDots else column
            val text = fit(paint, cell.text, area - ColumnPadding * 2 - IconDots - IconGap)
            val iconWidth = if (cell.icon != null) IconDots + IconGap else 0
            val left = if (cells.size == 1) (widthDots - iconWidth - paint.measureText(text).toInt()) / 2 else index * column + ColumnPadding
            cell.icon?.let { drawIcon(bitmap, it, left) }
            val baseline = SocialRowDots / 2f - (paint.ascent() + paint.descent()) / 2
            canvas.drawText(text, (left + iconWidth).toFloat(), baseline, paint)
        }
        return pack(bitmap)
    } finally {
        bitmap.recycle()
    }
}

private fun drawIcon(bitmap: Bitmap, icon: ByteArray, left: Int) {
    val top = (SocialRowDots - IconDots) / 2
    for (y in 0 until IconDots) {
        for (x in 0 until IconDots) {
            val byte = icon.getOrNull(y * IconRowBytes + x / BitsPerByte)?.toInt() ?: 0
            if (byte and (0x80 ushr (x % BitsPerByte)) != 0) bitmap.setPixel(left + x, top + y, Color.BLACK)
        }
    }
}

/** Nama yang tidak muat dipotong dengan tanda elipsis supaya tidak menabrak kolom sebelahnya. */
private fun fit(paint: Paint, text: String, limit: Int): String {
    if (paint.measureText(text) <= limit) return text
    val kept = paint.breakText(text, true, limit - paint.measureText(Ellipsis), null)
    return text.take(kept) + Ellipsis
}

private fun pack(bitmap: Bitmap): ByteArray {
    val rowBytes = bitmap.width / BitsPerByte
    val out = ByteArray(rowBytes * bitmap.height)
    for (y in 0 until bitmap.height) {
        for (x in 0 until bitmap.width) {
            if (bitmap.getPixel(x, y) and 0xFF < DarkLimit) {
                val index = y * rowBytes + x / BitsPerByte
                out[index] = (out[index].toInt() or (0x80 ushr (x % BitsPerByte))).toByte()
            }
        }
    }
    return out
}
