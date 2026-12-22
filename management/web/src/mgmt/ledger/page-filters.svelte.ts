import { Filters } from '$lib/components/filter/filters.svelte';
import type { FilterOption } from '$lib/components/filter/types';
import { account } from '../account.svelte';
import { ledgerText as text } from '../text';
import { ledgerFilter } from './filter.svelte';

/** Satu filter milik halaman: `read` dan `write` menunjuk ke tempat nilainya disimpan. */
export type PageFilter = { key: string; label: string; options: FilterOption[]; empty?: string; read: () => string; write: (value: string) => void };

/** Filter "Tampilkan" daftar catatan uang: catatan yang dibatalkan disembunyikan sampai diminta; `list` membuat pilihannya diingat per daftar. Dipanggil saat komponen dibuat. */
export function voidedFilter(list: string): { filter: PageFilter; readonly included: boolean } {
	let included = $state(false);
	const options = [
		{ value: 'valid', label: text.showValid },
		{ value: 'all', label: text.showWithVoided }
	];
	return {
		// Pilihan bawaan dibaca kosong supaya tidak tampil sebagai filter yang sedang aktif.
		filter: { key: `${list}-voided`, label: text.show, options, empty: 'valid', read: () => (included ? 'all' : ''), write: (value) => (included = value === 'all') },
		get included() {
			return included;
		}
	};
}

/** Filter halaman Management dengan tombol dan chip yang sama dengan web admin; cabang selalu ada, bulan bila diminta. Dipanggil saat komponen dibuat. */
export function pageFilters({ month = true, extra = [] }: { month?: boolean; extra?: PageFilter[] } = {}): Filters {
	const branches = (): FilterOption[] => (account.me?.outlets ?? []).map((outlet) => ({ value: outlet.id, label: outlet.name }));
	const period: PageFilter = { key: 'month', label: text.month, options: ledgerFilter.months, empty: ledgerFilter.months[0]!.value, read: () => ledgerFilter.month, write: (value) => (ledgerFilter.month = value) };
	const branch: PageFilter = { key: 'branch', label: text.branch, options: branches(), read: () => ledgerFilter.outletId, write: (value) => (ledgerFilter.outletId = value) };
	const bound = [...extra, ...(month ? [period] : []), branch];
	const filters = new Filters(
		bound.map(({ key, label, options, empty }) => ({ kind: 'select' as const, key, label, options, empty })),
		Object.fromEntries(bound.filter((item) => item.read() !== '').map((item) => [item.key, item.read()]))
	);

	$effect(() => {
		filters.setOptions('branch', branches());
		// Akun yang dibatasi cabang tidak boleh membaca gabungan, jadi pilihan kosong berarti cabang pertamanya.
		const def = filters.defs.find((item) => item.key === 'branch');
		if (def) def.empty = account.me && !account.me.all_outlets ? account.me.outlets[0]?.id : undefined;
	});
	$effect(() => {
		for (const item of bound) item.write(filters.get(item.key) ?? '');
	});
	return filters;
}
