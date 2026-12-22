package id.kongstudio.cafe.feature.cashier

private const val HundredthsPerWhole = 10_000L
private const val PriceStep = 100L

internal class OrderTotals(val subtotal: Long, val discount: Long, val tax: Long, val service: Long, val total: Long)

// Rumusnya sama persis dengan `app/core/orders/totals.py` di server: persen per baris, diskon dibagi rata, dibulatkan sekali ke Rp 100.
internal fun orderTotals(lines: List<CartLine>, discount: Long): OrderTotals {
    val subtotal = lines.sumOf { it.subtotal }
    val taxable = (subtotal - discount).coerceAtLeast(0)

    fun charge(percentHundredths: (CashierItem) -> Long): Long {
        if (subtotal <= 0) return 0
        val weighted = lines.sumOf { it.subtotal * percentHundredths(it.item) }
        // Dipecah jadi hasil bagi dan sisa supaya perkalian tidak meluap di pesanan besar.
        val scaled = weighted / subtotal * taxable + weighted % subtotal * taxable / subtotal
        val step = HundredthsPerWhole * PriceStep
        return (scaled + step / 2) / step * PriceStep
    }

    val tax = charge { it.taxHundredths }
    val service = charge { it.serviceHundredths }
    return OrderTotals(subtotal, discount, tax, service, taxable + tax + service)
}

/** Persen seperti yang diterima server: 1050 menjadi "10.50". */
internal fun percentField(hundredths: Long): String = "${hundredths / 100}.${(hundredths % 100).toString().padStart(2, '0')}"
