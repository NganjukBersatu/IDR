<script lang="ts">
	import { goto } from '$app/navigation';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { listTitles } from '$mgmt/text';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters, voidedFilter } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { capitalApi, type CapitalMovement } from '$mgmt/capital/api';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { capitalText as text, movementKindText } from '$mgmt/text';

	let rows = $state<CapitalMovement[]>([]);
	let funds = $state<CashAccount[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;


	const canRecord = $derived(account.permissions.has('ledger.record'));
	const fundName = (fundId: string): string => funds.find((fund) => fund.id === fundId)?.name ?? '';
	const columns: Column<CapitalMovement>[] = [
		{ key: 'date', label: text.date, value: (row) => formatDate(row.moved_on), align: 'left' },
		{ key: 'kind', label: text.kind, value: (row) => movementKindText[row.kind] ?? row.kind, align: 'left' },
		{ key: 'memo', label: text.memo, value: (row) => (row.voided ? `${row.description} (${text.voidedRow})` : row.description), align: 'left' },
		{ key: 'account', label: text.account, value: (row) => fundName(row.cash_account_id), align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'line-through text-brand-muted' : 'font-semibold') }
	];

	const voided = voidedFilter('capital');
	const filters = pageFilters({ month: false, extra: [voided.filter] });

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const [page, accounts] = await Promise.all([capitalApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null, voided.included), more ? Promise.resolve(funds) : ledgerApi.cashAccounts()]);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.movements] : page.movements;
			nextToken = page.next_page_token;
			funds = accounts;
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
		void ledgerFilter.range.outlet_id;
		void voided.included;
		void load();
	});

</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canRecord}<Button label={text.add} icon="plus" variant="primary" href="/modal/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noMovements}</p>
			{#if canRecord}<p class="mt-1 text-sm text-brand-muted">{text.noMovementsHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.capital}>
			<DataTable unit="catatan" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/modal/${row.id}`)} />
		</ListCard>
	{/if}
</div>

