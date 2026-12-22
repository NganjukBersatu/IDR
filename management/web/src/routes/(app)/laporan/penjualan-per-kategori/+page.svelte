<script lang="ts">
	import ExportButton from '$mgmt/reports/ExportButton.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import { reportApi, type CategorySales } from '$mgmt/reports/api';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	type DayRow = { key: string; label: string; cells: Map<string, number>; total: number };

	const TOTAL = 'total';

	let data = $state<CategorySales | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	// Kolom kategori diurutkan dari penjualan terbesar supaya yang penting terlihat tanpa menggulir.
	const categories = $derived.by(() => {
		const found = new Map<string, { id: string; name: string; total: number }>();
		for (const row of data?.rows ?? []) {
			const entry = found.get(row.category_id) ?? { id: row.category_id, name: row.name ?? text.noCategory, total: 0 };
			entry.total += Number(row.sales);
			found.set(row.category_id, entry);
		}
		return [...found.values()].sort((a, b) => b.total - a.total);
	});

	const rows = $derived.by((): DayRow[] => {
		const days = new Map<string, DayRow>();
		for (const row of data?.rows ?? []) {
			const day = days.get(row.day) ?? { key: row.day, label: formatDate(row.day), cells: new Map<string, number>(), total: 0 };
			day.cells.set(row.category_id, Number(row.sales));
			day.total += Number(row.sales);
			days.set(row.day, day);
		}
		const listed = [...days.values()];
		if (listed.length === 0) return [];
		const sum: DayRow = { key: TOTAL, label: text.dayTotal, cells: new Map(categories.map((category) => [category.id, category.total])), total: categories.reduce((all, category) => all + category.total, 0) };
		return [...listed, sum];
	});

	const bold = (row: DayRow): string => (row.key === TOTAL ? 'font-semibold' : '');

	const columns = $derived.by((): Column<DayRow>[] => [
		{ key: 'day', label: text.dayColumn, value: (row) => row.label, align: 'left', class: bold },
		...categories.map((category): Column<DayRow> => ({ key: category.id || 'none', label: category.name, value: (row) => formatRupiah(row.cells.get(category.id) ?? 0), align: 'right', class: bold })),
		{ key: TOTAL, label: text.dayTotal, value: (row) => formatRupiah(row.total), align: 'right', class: () => 'font-semibold' }
	]);

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.categorySales(ledgerFilter.range);
			if (mine === request) data = result;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void ledgerFilter.range;
		void load();
	});

	const filters = pageFilters();

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.categorySales} description={text.categorySalesDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportCategorySales(ledgerFilter.range, fileFormat)} disabled={loading || rows.length === 0 || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noCategoryProfit}</p>
			<p class="mt-1 text-sm text-brand-muted">{text.noCategoryProfitHint}</p>
		</Card>
	{:else}
		<Card padded={false} class={loading ? 'opacity-60' : ''}>
			<DataTable {columns} {rows} rowKey={(row) => row.key} />
		</Card>
		<p class="text-sm text-brand-muted">{text.categorySalesNote}</p>
	{/if}
</div>
