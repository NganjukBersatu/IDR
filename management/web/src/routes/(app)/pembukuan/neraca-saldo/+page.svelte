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
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { ledgerApi, type BalanceRow, type TrialBalance } from '$mgmt/ledger/api';
	import { shownBalance } from '$mgmt/ledger/balance';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { accountKindText, ledgerText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<TrialBalance | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	// Akun yang tidak bersaldo dan tidak bergerak disembunyikan; daftar lengkap ada di Bagan Akun.
	const moving = $derived((data?.rows ?? []).filter((row) => Number(row.opening) !== 0 || Number(row.debit) !== 0 || Number(row.credit) !== 0));

	const columns: Column<BalanceRow>[] = [
		{ key: 'code', label: text.code, value: (row) => row.code, align: 'left' },
		{ key: 'name', label: text.account, value: (row) => row.name, align: 'left' },
		{ key: 'kind', label: text.kind, value: (row) => accountKindText[row.kind] ?? row.kind, align: 'left' },
		{ key: 'opening', label: text.opening, value: (row) => formatRupiah(shownBalance(row.kind, row.opening)), align: 'right' },
		{ key: 'debit', label: text.debit, value: (row) => formatRupiah(row.debit), align: 'right' },
		{ key: 'credit', label: text.credit, value: (row) => formatRupiah(row.credit), align: 'right' },
		{ key: 'closing', label: text.closing, value: (row) => formatRupiah(shownBalance(row.kind, row.closing)), align: 'right' }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await ledgerApi.trialBalance(ledgerFilter.range);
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

<PageHeader title={text.trialBalance} description={text.trialBalanceDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => ledgerApi.exportTrialBalance(ledgerFilter.range, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		{#if !loading && moving.length === 0}
			<Card>
				<p class="text-base font-semibold">{text.noEntries}</p>
				<p class="mt-1 text-sm text-brand-muted">{text.noEntriesHint}</p>
			</Card>
		{:else}
		<Card padded={false}>
			<DataTable {columns} rows={moving} rowKey={(row) => row.account_id} {loading} onopen={(row) => void goto(`/pembukuan/buku-besar?akun=${row.account_id}`)} />
			{#if data}
				<div class="flex flex-wrap justify-end gap-x-8 gap-y-1 border-t border-brand-tint px-4 py-3 text-sm font-semibold tabular-nums">
					<span>{format(text.totalDebit, { amount: formatRupiah(data.total_debit) })}</span>
					<span>{format(text.totalCredit, { amount: formatRupiah(data.total_credit) })}</span>
				</div>
			{/if}
		</Card>
		{/if}
	{/if}
</div>
