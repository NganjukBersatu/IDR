<script lang="ts">
	import ExportButton from '$mgmt/reports/ExportButton.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { ledgerApi, type Account, type LedgerPage, type Movement } from '$mgmt/ledger/api';
	import { shownBalance } from '$mgmt/ledger/balance';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { ledgerText as text, sourceText } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	const ACCOUNT_PARAM = 'akun';

	let accounts = $state<Account[]>([]);
	let result = $state<LedgerPage | null>(null);
	let rows = $state<Movement[]>([]);
	let loading = $state(false);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;

	const accountId = $derived(page.url.searchParams.get(ACCOUNT_PARAM) ?? '');
	const options = $derived(accounts.map((item) => ({ value: item.id, label: `${item.code} · ${item.name}` })));
	const kind = $derived(result?.account.kind ?? 'asset');
	const columns: Column<Movement>[] = $derived([
		{ key: 'date', label: text.date, value: (row) => formatDate(row.entry_date), align: 'left' },
		{ key: 'memo', label: text.description, value: (row) => row.memo, align: 'left' },
		{ key: 'source', label: text.source, value: (row) => sourceText[row.source_type] ?? row.source_type, align: 'left' },
		{ key: 'debit', label: text.debit, value: (row) => (Number(row.debit) ? formatRupiah(row.debit) : ''), align: 'right' },
		{ key: 'credit', label: text.credit, value: (row) => (Number(row.credit) ? formatRupiah(row.credit) : ''), align: 'right' },
		{ key: 'balance', label: text.balance, value: (row) => formatRupiah(shownBalance(kind, row.running_balance)), align: 'right' }
	]);

	function choose(id: string): void {
		const target = new URL(page.url);
		target.searchParams.set(ACCOUNT_PARAM, id);
		void goto(target, { replaceState: true, keepFocus: true, noScroll: true });
	}

	async function load(more = false, quiet = false): Promise<void> {
		if (!accountId) return;
		const mine = more ? request : ++request;
		if (more) loadingMore = true;
		else if (!quiet) loading = true;
		problem = '';
		try {
			const next = await ledgerApi.movements(accountId, ledgerFilter.range, more ? (result?.next_page_token ?? null) : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...next.rows] : next.rows;
			result = next;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) {
				loading = false;
				loadingMore = false;
			}
		}
	}

	$effect(() => {
		ledgerApi
			.accounts()
			.then((list) => (accounts = list.filter((item) => !item.archived)))
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});

	$effect(() => {
		void ledgerFilter.range;
		void accountId;
		void load();
	});

	const filters = pageFilters();

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(false, true)));
</script>

<PageHeader title={text.ledger} description={text.ledgerDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => ledgerApi.exportMovements(accountId, ledgerFilter.range, fileFormat)} disabled={loading || problem !== '' || accountId === ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<div class="flex flex-col gap-3">
		<div class="laptop:max-w-2xl"><SelectField label={text.account} value={accountId} {options} empty={text.chooseAccount} onchange={choose} /></div>
		<FilterChips {filters} />
	</div>
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if accountId}
		<Card padded={false}>
			{#if result}
				<div class="flex justify-between gap-3 border-b border-brand-tint px-4 py-3 text-sm">
					<span class="font-semibold">{text.opening}</span>
					<span class="font-semibold tabular-nums">{formatRupiah(shownBalance(kind, result.opening))}</span>
				</div>
			{/if}
			{#if !loading && rows.length === 0}
				<p class="px-4 py-6 text-sm text-brand-muted">{text.noMovements}</p>
			{:else}
				<DataTable unit="baris" more={!!result?.next_page_token} onmore={() => load(true)} {columns} {rows} rowKey={(row) => `${row.entry_id}:${row.running_balance}`} {loading} />
			{/if}
		</Card>
	{:else}
		<Card><p class="text-sm text-brand-muted">{text.chooseAccountHint}</p></Card>
	{/if}
</div>
