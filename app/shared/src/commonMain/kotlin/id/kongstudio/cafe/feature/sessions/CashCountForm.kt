package id.kongstudio.cafe.feature.sessions

import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import id.kongstudio.cafe.core.format.formatRupiah
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.session_count_coin
import id.kongstudio.cafe.resources.session_count_hint
import id.kongstudio.cafe.resources.session_count_remark
import id.kongstudio.cafe.resources.session_count_total
import id.kongstudio.cafe.ui.component.apptext.AppText
import id.kongstudio.cafe.ui.component.apptext.TextRole
import id.kongstudio.cafe.ui.component.textfield.AppTextField
import id.kongstudio.cafe.ui.theme.AppTheme
import org.jetbrains.compose.resources.stringResource

internal const val MaxCountQuantity = 100_000
private const val QuantityDigits = 6
private const val MaxRemarkLength = 100

/** Pecahan rupiah yang dihitung saat tutup sesi, sama dengan daftar di server; [coin] membedakan Rp1.000 logam dari kertas. */
internal class Denomination(val value: Long, val coin: Boolean) {
    val kind: String get() = if (coin) "coin" else "note"
}

internal val CashDenominations: List<Denomination> = listOf(
    Denomination(100_000, false),
    Denomination(50_000, false),
    Denomination(20_000, false),
    Denomination(10_000, false),
    Denomination(5_000, false),
    Denomination(2_000, false),
    Denomination(1_000, false),
    Denomination(1_000, true),
    Denomination(500, true),
    Denomination(200, true),
    Denomination(100, true),
)

/** Baris yang sudah diisi dari ketikan per pecahan; null bila belum ada yang diisi atau ada jumlah di luar batas. */
internal fun countedLines(typed: Map<Int, String>, remarks: Map<Int, String>): List<CashCountLine>? {
    val lines = typed.mapNotNull { (index, text) ->
        text.toIntOrNull()?.let { CashCountLine(CashDenominations[index], it, remarks[index]?.trim()?.takeIf(String::isNotEmpty)) }
    }
    return lines.takeIf { it.isNotEmpty() && it.none { line -> line.quantity > MaxCountQuantity } }
}

internal fun totalOf(lines: List<CashCountLine>): Long = lines.sumOf { it.denomination.value * it.quantity }

/** Formulir hitung uang: jumlah lembar atau keping per pecahan, subtotal tiap baris, total otomatis, dan keterangan untuk pecahan yang diisi. */
@Composable
internal fun CashCountForm(
    typed: Map<Int, String>,
    remarks: Map<Int, String>,
    onChange: (Map<Int, String>) -> Unit,
    onRemarksChange: (Map<Int, String>) -> Unit,
) {
    AppText(text = stringResource(Res.string.session_count_hint), role = TextRole.Body, color = AppTheme.colors.contentMuted)
    CashDenominations.forEachIndexed { index, denomination ->
        val text = typed[index].orEmpty()
        val quantity = text.toIntOrNull()
        val amount = formatRupiah(denomination.value)
        AppTextField(
            value = text,
            onValueChange = { next ->
                val digits = next.filter { it.isDigit() }.take(QuantityDigits)
                onChange(if (digits.isEmpty()) typed - index else typed + (index to digits))
            },
            label = if (denomination.coin) stringResource(Res.string.session_count_coin, amount) else amount,
            isError = quantity != null && quantity > MaxCountQuantity,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            trailing = {
                AppText(
                    text = formatRupiah(denomination.value * (quantity ?: 0)),
                    role = TextRole.Label,
                    color = AppTheme.colors.contentMuted,
                    modifier = Modifier.padding(end = AppTheme.spacing.md),
                )
            },
        )
        if (quantity != null) {
            AppTextField(
                value = remarks[index].orEmpty(),
                onValueChange = { next -> onRemarksChange(if (next.isEmpty()) remarks - index else remarks + (index to next.take(MaxRemarkLength))) },
                label = stringResource(Res.string.session_count_remark, amount),
            )
        }
    }
    AppText(
        text = stringResource(Res.string.session_count_total, formatRupiah(countedLines(typed, remarks)?.let(::totalOf) ?: 0L)),
        role = TextRole.Section,
    )
}
