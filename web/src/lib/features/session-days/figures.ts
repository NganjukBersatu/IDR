import type { SessionDay } from '$lib/api/types';
import { EMPTY_VALUE, formatNumber, formatRupiah, formatSigned } from '$lib/format/currency';
import { sessionDaysText } from '$lib/text/session-days';
import { format } from '$lib/text/format';

/** The figures at the top of one day, in the order a cashier closes a session: revenue, then what left the till, then how it came out. */
export function dayFigures(day: SessionDay) {
	return [
		{ label: sessionDaysText.revenue, value: formatRupiah(day.revenue), emphasis: 'total' as const },
		{ label: sessionDaysText.cashRevenue, value: formatRupiah(day.cash_revenue) },
		{ label: sessionDaysText.nonCashRevenue, value: formatRupiah(day.non_cash_revenue) },
		{ label: sessionDaysText.transactions, value: format(sessionDaysText.validAndVoided, { valid: formatNumber(day.transactions, 0), voided: formatNumber(day.voided_transactions, 0) }) },
		{ label: sessionDaysText.promoDiscount, value: formatRupiah(day.discount_total) },
		{ label: sessionDaysText.voidedValue, value: formatRupiah(day.voided_total) },
		{ label: sessionDaysText.expenses, value: formatRupiah(day.expenses) },
		{ label: sessionDaysText.difference, value: day.difference === null ? EMPTY_VALUE : formatSigned(day.difference) }
	];
}
