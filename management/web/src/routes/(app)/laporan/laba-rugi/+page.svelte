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
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type ProfitAndLoss } from '$mgmt/reports/api';
	import { profitAndLossLines } from '$mgmt/reports/lines';
	import Statement from '$mgmt/reports/Statement.svelte';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<ProfitAndLoss | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const empty = $derived(
		data !== null && [data.revenue, data.cost_of_sales, data.operating_expenses, data.other_income, data.other_expenses].every((part) => part.rows.length === 0)
	);

	const lines = $derived(data ? profitAndLossLines(data) : []);

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.profitAndLoss(ledgerFilter.range);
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

<PageHeader title={text.profitAndLoss} description={text.profitAndLossDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportProfitAndLoss(ledgerFilter.range, fileFormat)} disabled={loading || empty || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if empty}
		<Card>
			<p class="text-base font-semibold">{text.noProfitAndLoss}</p>
			<p class="mt-1 text-sm text-brand-muted">{text.noProfitAndLossHint}</p>
		</Card>
	{:else}
		<Card class={loading ? 'opacity-60' : ''}>
			<Statement {lines} caption={text.profitAndLoss} />
		</Card>
	{/if}
</div>
