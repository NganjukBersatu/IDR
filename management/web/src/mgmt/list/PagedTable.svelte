<script lang="ts" generics="T">
	import type { ComponentProps } from 'svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import { pageOf } from '$lib/components/pager/page-of';
	import { pageSize } from '$lib/components/pager/size.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';

	/** Satu-satunya tabel daftar Management: DataTable web admin berikut pagination-nya; baris tidak dibentangkan, rincian ada di halaman sendiri. */
	let {
		rows,
		loading = false,
		unit = 'data',
		more = false,
		onmore,
		...table
	}: Omit<ComponentProps<typeof DataTable<T>>, 'detail' | 'onunfold'> & {
		unit?: string;
		/** Server masih punya baris berikutnya; `onmore` mengambilnya saat halaman yang diminta belum ada. */
		more?: boolean;
		onmore?: () => Promise<void>;
	} = $props();

	const MAX_FETCHES = 4;

	let page = $state(1);
	let fetching = $state(false);
	const shown = $derived(pageOf(rows, page));

	$effect(() => {
		if (loading) page = 1;
	});

	async function turn(next: number): Promise<void> {
		fetching = true;
		try {
			// Satu halaman server bisa lebih kecil dari satu halaman tabel, jadi diambil sampai cukup atau habis.
			for (let tries = 0; tries < MAX_FETCHES && more && onmore && next * pageSize.value > rows.length; tries++) await onmore();
		} finally {
			fetching = false;
		}
		page = next;
	}
</script>

<DataTable {...table} rows={shown.rows} {loading} />
{#if !loading && rows.length > 0}
	<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
		<Pager page={shown.page} total={rows.length} {unit} list={table.columns.map((column) => column.key).join()} {more} disabled={fetching} onchange={(next) => void turn(next)} />
	</div>
{/if}
