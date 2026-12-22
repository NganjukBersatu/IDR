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
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate, shiftDays } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { projectionApi, type CashProjection, type ProjectionWeek } from '$mgmt/projections/api';
	import { cashProjectionText as text, reportText } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	const HORIZONS = [4, 8, 13, 26];

	let weeks = $state('8');
	let data = $state<CashProjection | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const negative = (amount: string): boolean => Number(amount) < 0;
	const columns: Column<ProjectionWeek>[] = [
		{ key: 'week', label: text.week, value: (row) => `${formatDate(row.start)} – ${formatDate(shiftDays(row.end, -1))}`, align: 'left' },
		{ key: 'opening', label: text.opening, value: (row) => formatRupiah(row.opening_cash), align: 'right' },
		{ key: 'inflow', label: text.inflow, value: (row) => formatRupiah(row.estimated_net_inflow), align: 'right' },
		{ key: 'obligations', label: text.obligations, value: (row) => formatRupiah(row.known_obligations), align: 'right' },
		{ key: 'closing', label: text.closing, value: (row) => formatRupiah(row.closing_cash), align: 'right', class: (row) => (negative(row.closing_cash) ? 'font-semibold text-danger-700' : 'font-semibold') }
	];
	const undated = $derived.by((): Detail[] => {
		if (!data) return [];
		const owed = data.undated_obligations;
		return [
			{ label: text.undatedPayables, value: formatRupiah(owed.payables) },
			{ label: text.undatedLoans, value: formatRupiah(owed.loans) },
			{ label: text.salesTax, value: formatRupiah(owed.sales_tax) },
			{ label: text.total, value: formatRupiah(owed.total), strong: true }
		];
	});

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const found = await projectionApi.cash(Number(weeks), ledgerFilter.range.outlet_id ?? null);
			if (mine === request) data = found;
		} catch (error) {
			if (mine === request) problem = userMessage(error, reportText.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void weeks;
		void ledgerFilter.range.outlet_id;
		void load();
	});

	const filters = pageFilters({ month: false, extra: [{ key: 'proyeksi-kas-horizon', label: text.horizon, options: HORIZONS.map((count) => ({ value: String(count), label: format(text.weeks, { count: String(count) }) })), empty: '8', read: () => weeks, write: (value) => (weeks = value) }] });

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => projectionApi.exportCash(Number(weeks), ledgerFilter.range.outlet_id ?? null, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={reportText.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data}
		{#if data.first_shortfall_week && data.first_shortfall_amount}
			<Banner tone="danger" icon="alert-triangle">{format(text.shortfall, { amount: formatRupiah(data.first_shortfall_amount), date: formatDate(data.first_shortfall_week) })}</Banner>
		{:else}
			<Banner tone="success" icon="circle-check">{format(text.noShortfall, { count: weeks })}</Banner>
		{/if}
		{#if data.daily_estimate === null}
			<Banner tone="info" icon="info-circle">{format(text.historyNeeded, { days: String(data.days_needed) })}</Banner>
		{/if}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<SummaryCard label={text.cashToday} caption={text.cashTodayCaption} value={formatRupiah(data.cash)} icon="cash" accent="plain" />
			{#if data.daily_estimate !== null}
				<SummaryCard label={text.dailyEstimate} caption={text.dailyEstimateCaption} value={formatRupiah(data.daily_estimate)} icon="trending-up" accent={negative(data.daily_estimate) ? 'red' : 'plain'} />
			{/if}
		</div>
		<Card padded={false}>
			<CardHeader title={text.weeksTitle} description={text.weeksDescription} divided />
			<DataTable {columns} rows={data.weeks} rowKey={(row) => row.start} {loading} />
		</Card>
		<Card>
			<CardHeader title={text.undated} description={text.undatedDescription} />
			<div class="mt-4"><DetailList details={undated} /></div>
		</Card>
		<p class="text-sm text-brand-muted">{text.estimateNote}</p>
	{/if}
</div>
