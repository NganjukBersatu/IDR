import { formatMonthYear, todayIso } from '$lib/date/range';
import { account } from '$mgmt/account.svelte';
import { monthRange } from './balance';
import type { Range } from './api';

// Usaha tanpa tanggal mulai (belum ada data POS) memakai dua tahun terakhir; batas atas menjaga daftar tetap pendek.
const DEFAULT_MONTHS_BACK = 24;
const MAX_MONTHS_BACK = 60;

function monthOf(iso: string): string {
	return iso.slice(0, 7);
}

function shiftMonth(month: string, by: number): string {
	const [year, monthNumber] = month.split('-').map(Number) as [number, number];
	const index = year * 12 + (monthNumber - 1) + by;
	return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`;
}

function monthsBetween(from: string, to: string): number {
	const [fromYear, fromMonth] = from.split('-').map(Number) as [number, number];
	const [toYear, toMonth] = to.split('-').map(Number) as [number, number];
	return (toYear - fromYear) * 12 + (toMonth - fromMonth);
}

/** Bulan dan cabang yang sedang dilihat di halaman pembukuan; dipakai bersama semua halaman supaya pilihan tidak hilang saat berpindah. */
class LedgerFilter {
	month = $state(monthOf(todayIso()));
	outletId = $state('');

	months = $derived.by(() => {
		const current = monthOf(todayIso());
		const start = account.me?.books_start_on;
		// shortcut: bulan sebelum 60 bulan terakhir tidak ditawarkan, naikkan batas bila ada usaha yang lebih tua.
		const count = start ? Math.min(Math.max(monthsBetween(monthOf(start), current) + 1, 1), MAX_MONTHS_BACK) : DEFAULT_MONTHS_BACK;
		return Array.from({ length: count }, (_, offset) => {
			const value = shiftMonth(current, -offset);
			return { value, label: formatMonthYear(`${value}-01`) };
		});
	});

	range = $derived<Range>({ ...monthRange(this.month), outlet_id: this.outletId || null });
}

export const ledgerFilter = new LedgerFilter();
