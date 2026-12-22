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
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatPercentOrDash, formatRupiah } from '$lib/format/currency';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type CategoryProfit, type CategoryRow } from '$mgmt/reports/api';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<CategoryProfit | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const salesBelowExpenses = $derived(data !== null && Number(data.ratios.expense_percent) > 100);

	const columns: Column<CategoryRow>[] = [
		{ key: 'name', label: text.category, value: (row) => row.name ?? text.noCategory, align: 'left' },
		{ key: 'qty', label: text.soldQty, value: (row) => String(row.qty), align: 'right' },
		{ key: 'sales', label: text.sales, value: (row) => formatRupiah(row.sales), align: 'right' },
		{ key: 'cost', label: text.cost, value: (row) => formatRupiah(row.cost), align: 'right' },
		{ key: 'profit', label: text.grossProfitColumn, value: (row) => formatRupiah(row.gross_profit), align: 'right', class: (row) => (Number(row.gross_profit) < 0 ? 'font-semibold text-danger-700' : 'font-semibold') },
		{ key: 'margin', label: text.margin, value: (row) => formatPercentOrDash(row.margin_percent), align: 'right' },
		{ key: 'share', label: text.salesShare, value: (row) => formatPercentOrDash(row.share_percent), align: 'right' }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.categoryProfit(ledgerFilter.range);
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

<PageHeader title={text.categoryProfit} description={text.categoryProfitDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportCategoryProfit(ledgerFilter.range, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data}
		{#if salesBelowExpenses}
			<Banner tone="info" icon="info-circle">{text.salesBelowExpenses}</Banner>
		{/if}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2 laptop:grid-cols-4">
			<SummaryCard label={text.grossMargin} caption={text.ratioCaption} value={formatPercentOrDash(data.ratios.gross_margin_percent)} icon="percentage" accent="plain" />
			<SummaryCard label={text.netMargin} caption={text.ratioCaption} value={formatPercentOrDash(data.ratios.net_margin_percent)} icon="percentage" accent={Number(data.ratios.net_margin_percent) < 0 ? 'red' : 'plain'} />
			<SummaryCard label={text.costRatio} caption={text.ratioCaption} value={formatPercentOrDash(data.ratios.cost_of_sales_percent)} icon="percentage" accent="plain" />
			<SummaryCard label={text.expenseRatio} caption={text.ratioCaption} value={formatPercentOrDash(data.ratios.expense_percent)} icon="percentage" accent="plain" />
		</div>
		{#if data.rows.length === 0}
			<Card>
				<p class="text-base font-semibold">{text.noCategoryProfit}</p>
				<p class="mt-1 text-sm text-brand-muted">{text.noCategoryProfitHint}</p>
			</Card>
		{:else}
			<Card padded={false} class={loading ? 'opacity-60' : ''}>
				<DataTable {columns} rows={data.rows} rowKey={(row) => row.category_id} />
			</Card>
			<p class="text-sm text-brand-muted">{text.categoryEstimate}</p>
		{/if}
	{/if}
</div>
