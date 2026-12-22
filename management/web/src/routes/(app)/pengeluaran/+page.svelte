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
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { operatingExpensesApi, type OperatingExpense, type ExpenseChoices } from '$mgmt/operating-expenses/api';
	import { operatingExpenseText as text } from '$mgmt/text';

	let rows = $state<OperatingExpense[]>([]);
	let choices = $state<ExpenseChoices>({ cash_accounts: [], categories: [] });
	let nextToken = $state('');
	let loading = $state(true);
	let problem = $state('');
	let request = 0;


	const canRecord = $derived(account.permissions.has('operating_expense.record'));
	const nameOf = (list: { id: string; name: string }[], id: string): string => list.find((item) => item.id === id)?.name ?? '';
	const columns: Column<OperatingExpense>[] = [
		{ key: 'date', label: text.date, value: (row) => formatDate(row.spent_on), align: 'left' },
		{ key: 'memo', label: text.memo, value: (row) => (row.voided ? `${row.description} (${text.voidedRow})` : row.description), align: 'left' },
		{ key: 'category', label: text.category, value: (row) => (row.category_id ? nameOf(choices.categories, row.category_id) : text.otherExpense), align: 'left' },
		{ key: 'cash', label: text.cashAccount, value: (row) => nameOf(choices.cash_accounts, row.cash_account_id), align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'line-through text-brand-muted' : 'font-semibold') }
	];

	const voided = voidedFilter('expenses');
	const filters = pageFilters({ month: false, extra: [voided.filter] });

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (!more) loading = true;
		problem = '';
		try {
			const [page, options] = await Promise.all([operatingExpensesApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null, voided.included), more ? Promise.resolve(choices) : operatingExpensesApi.choices()]);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.expenses] : page.expenses;
			nextToken = page.next_page_token;
			choices = options;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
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
		{#if canRecord}<Button label={text.add} icon="plus" variant="primary" href="/pengeluaran/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noExpenses}</p>
			{#if canRecord}<p class="mt-1 text-sm text-brand-muted">{text.noExpensesHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.operatingExpenses}>
			<DataTable unit="pengeluaran" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/pengeluaran/${row.id}`)} />
		</ListCard>
	{/if}
</div>

