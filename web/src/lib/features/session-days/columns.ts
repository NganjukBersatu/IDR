import type { SessionDay, SessionHistoryRow } from '$lib/api/types';
import type { Column } from '$lib/components/table/types';
import { EMPTY_VALUE, formatRupiah, formatSigned } from '$lib/format/currency';
import { formatWeekdayDay } from '$lib/format/datetime';
import { sessionHistoryColumns } from '../session-history/columns';
import { sessionDaysText } from '$lib/text/session-days';

export const sessionDayColumns: Column<SessionDay>[] = [
	{ key: 'hari', label: sessionDaysText.day, align: 'left', value: (item) => formatWeekdayDay(item.day) },
	{ key: 'sesi', label: sessionDaysText.sessions, value: (item) => String(item.sessions) },
	{ key: 'transaksi', label: sessionDaysText.transactions, value: (item) => String(item.transactions) },
	{ key: 'batal', label: sessionDaysText.voided, value: (item) => String(item.voided_transactions) },
	{ key: 'item', label: sessionDaysText.itemsSold, value: (item) => String(item.quantity) },
	{ key: 'pengeluaran', label: sessionDaysText.expenses, value: (item) => formatRupiah(item.expenses) },
	{ key: 'selisih', label: sessionDaysText.difference, value: (item) => (item.difference === null ? EMPTY_VALUE : formatSigned(item.difference)), class: (item) => (item.difference !== null && Number(item.difference) < 0 ? 'font-semibold text-danger-700' : '') },
	{ key: 'pendapatan', label: sessionDaysText.revenue, value: (item) => formatRupiah(item.revenue) }
];

/** The sessions of one day: the history columns with the voided transactions of each session before the difference. */
export const sessionOfDayColumns: Column<SessionHistoryRow>[] = sessionHistoryColumns.flatMap((column) =>
	column.key === 'selisih' ? [{ key: 'batal', label: sessionDaysText.voided, value: (row: SessionHistoryRow) => String(row.voided_transactions) }, column] : [column]
);
