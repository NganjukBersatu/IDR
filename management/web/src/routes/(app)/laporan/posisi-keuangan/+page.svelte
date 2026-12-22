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
	import { formatRupiah } from '$lib/format/currency';
	import { formatDate, shiftDays, todayIso } from '$lib/date/range';
	import { format } from '$lib/text/format';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type FinancialPosition } from '$mgmt/reports/api';
	import { positionLines } from '$mgmt/reports/lines';
	import Statement from '$mgmt/reports/Statement.svelte';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<FinancialPosition | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	// Akhir bulan yang dipilih; bulan berjalan memakai hari ini supaya tidak membaca tanggal yang belum terjadi.
	const on = $derived.by(() => {
		const monthEnd = shiftDays(ledgerFilter.range.end, -1);
		const today = todayIso();
		return monthEnd < today ? monthEnd : today;
	});

	const empty = $derived(data !== null && data.assets.rows.length === 0 && data.liabilities.rows.length === 0 && data.equity.rows.length === 0 && Number(data.accumulated_profit) === 0);

	const lines = $derived(data ? positionLines(data) : []);

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.financialPosition(on, ledgerFilter.range.outlet_id);
			if (mine === request) data = result;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void on;
		void ledgerFilter.range;
		void load();
	});

	const filters = pageFilters();

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.financialPosition} description={text.financialPositionDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportFinancialPosition(on, ledgerFilter.range.outlet_id, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data && empty}
		<Card>
			<p class="text-base font-semibold">{text.noPosition}</p>
			<p class="mt-1 text-sm text-brand-muted">{text.noPositionHint}</p>
		</Card>
	{:else if data}
		{#if !data.balanced}
			<Banner tone="danger" icon="alert-triangle">{text.unbalanced}</Banner>
		{/if}
		{#if Number(data.goods_received_unbilled) > 0}
			<Banner tone="warning" icon="file-invoice">{format(text.unbilledGoods, { amount: formatRupiah(data.goods_received_unbilled) })}</Banner>
		{/if}
		<Card class={loading ? 'opacity-60' : ''}>
			<p class="text-sm text-brand-muted">{format(text.positionOn, { date: formatDate(data.on) })}</p>
			<Statement {lines} caption={text.financialPosition} />
		</Card>
	{/if}
</div>
