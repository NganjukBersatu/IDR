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
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatNumber, formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { ledgerApi, type StockMutations, type StockRow } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { ledgerText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<StockMutations | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const used = (row: StockRow): number => Number(row.sale_value) + Number(row.usage_value);
	// Kuantitas keluar tidak disimpan; ia selisih saldo awal ditambah masuk dikurangi saldo akhir.
	const outQty = (row: StockRow): number => Number(row.opening_qty) + Number(row.in_qty) - Number(row.closing_qty);
	const columns: Column<StockRow>[] = [
		{ key: 'name', label: text.ingredient, value: (row) => row.name, align: 'left' },
		{ key: 'opening_qty', label: text.openingQty, value: (row) => formatNumber(row.opening_qty), align: 'right' },
		{ key: 'in_qty', label: text.inQty, value: (row) => formatNumber(row.in_qty), align: 'right' },
		{ key: 'out_qty', label: text.outQty, value: (row) => formatNumber(String(Math.round(outQty(row) * 1000) / 1000)), align: 'right' },
		{ key: 'closing_qty', label: text.closingQty, value: (row) => formatNumber(row.closing_qty), align: 'right' },
		{ key: 'opening_value', label: text.openingValue, value: (row) => formatRupiah(row.opening_value), align: 'right' },
		{ key: 'in_value', label: text.inValue, value: (row) => formatRupiah(row.in_value), align: 'right' },
		{ key: 'out_value', label: text.outValue, value: (row) => formatRupiah(String(Number(row.opening_value) + Number(row.in_value) - Number(row.closing_value))), align: 'right' },
		{ key: 'used', label: text.soldValue, value: (row) => formatRupiah(used(row)), align: 'right' },
		{ key: 'waste', label: text.wasteValue, value: (row) => formatRupiah(row.waste_value), align: 'right' },
		{ key: 'rnd', label: text.rndValue, value: (row) => formatRupiah(row.rnd_value), align: 'right' },
		{ key: 'adjust', label: text.adjustValue, value: (row) => formatRupiah(row.adjustment_value), align: 'right' },
		{ key: 'closing_value', label: text.closingValue, value: (row) => formatRupiah(row.closing_value), align: 'right' }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await ledgerApi.stockMutations(ledgerFilter.range);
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

<PageHeader title={text.stock} description={text.stockDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => ledgerApi.exportStockMutations(ledgerFilter.range, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && (data?.rows.length ?? 0) === 0}
		<Card>
			<p class="text-base font-semibold">{text.noStock}</p>
			<p class="mt-1 text-sm text-brand-muted">{text.noStockHint}</p>
		</Card>
	{:else}
		<Card padded={false}>
			<DataTable {columns} rows={data?.rows ?? []} rowKey={(row) => row.ingredient_id} {loading} />
			{#if data}
				<div class="flex flex-wrap justify-end gap-x-8 gap-y-1 border-t border-brand-tint px-4 py-3 text-sm font-semibold tabular-nums">
					<span>{format(text.totalOpening, { amount: formatRupiah(data.total_opening) })}</span>
					<span>{format(text.totalClosing, { amount: formatRupiah(data.total_closing) })}</span>
				</div>
			{/if}
		</Card>
	{/if}
</div>
