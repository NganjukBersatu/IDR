import type { TransactionRow } from '$lib/api/types';
import type { Column } from '$lib/components/table/types';
import { formatRupiah } from '$lib/format/currency';
import { formatDateTime, formatWeekdayDay } from '$lib/format/datetime';
import { financeText } from '$lib/text/finance';
import { taxReportText as text } from '$lib/text/tax-report';
import { termText } from '$lib/text/terms';
import type { TaxReportState } from './tax-report.svelte';

export type TaxLine = { date: string; label: string; sales: string; tax: string; paid: string };

export const taxColumns: Column<TaxLine>[] = [
	{ key: 'tanggal', label: text.date, align: 'left', value: (line) => line.label },
	{ key: 'penjualan', label: text.sales, value: (line) => formatRupiah(line.sales) },
	{ key: 'dibayar', label: text.paid, value: (line) => formatRupiah(line.paid) },
	{ key: 'pajak', label: text.title, value: (line) => formatRupiah(line.tax) }
];

export const taxOrderColumns: Column<TransactionRow>[] = [
	{ key: 'waktu', label: text.time, align: 'left', value: (row) => formatDateTime(row.created_at), sort: 'created_at' },
	{ key: 'nota', label: financeText.receiptNumber, align: 'left', value: (row) => row.receipt_number ?? row.id.slice(0, 8).toUpperCase(), sort: 'receipt' },
	{ key: 'kasir', label: text.cashier, align: 'left', value: (row) => row.cashier, sort: 'cashier' },
	{ key: 'metode', label: termText.method, align: 'left', value: (row) => row.method_label, sort: 'method' },
	{ key: 'total', label: text.paid, value: (row) => formatRupiah(row.total), sort: 'total' },
	{ key: 'pajak', label: text.title, value: (row) => formatRupiah(row.tax) }
];

export const taxLines = (report: TaxReportState): TaxLine[] =>
	report.days.map((row) => ({ date: row.date, label: formatWeekdayDay(row.date), sales: row.sales_income, tax: row.tax_income, paid: row.income_total }));

/** Isi unduhan: semua hari ditambah baris total untuk bahan lapor pajak. */
export function taxExportLines(report: TaxReportState): TaxLine[] {
	const total = report.data?.total;
	if (!total) return [];
	return [...taxLines(report), { date: '', label: termText.total, sales: total.sales_income, tax: total.tax_income, paid: total.income_total }];
}
