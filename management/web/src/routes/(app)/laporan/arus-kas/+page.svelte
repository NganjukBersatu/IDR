<script lang="ts">
	import ExportButton from '$mgmt/reports/ExportButton.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type CashFlow, type FlowRow } from '$mgmt/reports/api';
	import Statement, { type StatementLine } from '$mgmt/reports/Statement.svelte';
	import { flowSectionText, reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<CashFlow | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const negative = (amount: string): string => (Number(amount) < 0 ? 'text-danger-700' : '');

	const columns: Column<FlowRow>[] = [
		{ key: 'name', label: text.flowAccount, value: (row) => row.name, align: 'left' },
		{ key: 'inflow', label: text.inflow, value: (row) => formatRupiah(row.inflow), align: 'right' },
		{ key: 'outflow', label: text.outflow, value: (row) => formatRupiah(row.outflow), align: 'right' },
		{ key: 'net', label: text.net, value: (row) => formatRupiah(row.net), align: 'right', class: (row) => negative(row.net) }
	];

	const groups = $derived((data?.groups ?? []).filter((group) => group.rows.length > 0));

	const totals = $derived.by((): StatementLine[] =>
		data
			? [
					{ key: 'opening', label: text.openingCash, level: 'row', amount: data.opening_cash },
					{ key: 'change', label: text.netChange, level: 'row', amount: data.net_change },
					{ key: 'closing', label: text.closingCash, level: 'result', amount: data.closing_cash }
				]
			: []
	);

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.cashFlow(ledgerFilter.range);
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

<PageHeader title={text.cashFlow} description={text.cashFlowDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportCashFlow(ledgerFilter.range, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data}
		<Card class={loading ? 'opacity-60' : ''}>
			<Statement lines={totals} caption={text.cashFlow} />
		</Card>
		{#if groups.length === 0}
			<Card>
				<p class="text-base font-semibold">{text.noFlows}</p>
				<p class="mt-1 text-sm text-brand-muted">{text.noFlowsHint}</p>
			</Card>
		{/if}
		{#each groups as group (group.section)}
			<Card padded={false}>
				<CardHeader title={flowSectionText[group.section] ?? group.section} description={group.section === 'operating' ? text.customerReceiptsNote : undefined} divided>
					{#snippet actions()}<span class="text-base font-semibold tabular-nums {negative(group.net)}">{format(text.groupNet, { amount: formatRupiah(group.net) })}</span>{/snippet}
				</CardHeader>
				<DataTable {columns} rows={group.rows} rowKey={(row) => row.account_id} {loading} onopen={(row) => void goto(`/pembukuan/buku-besar?akun=${row.account_id}`)} />
			</Card>
		{/each}
	{/if}
</div>
