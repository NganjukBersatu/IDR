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
	import { otherReceiptsApi, type Receipt, type ReceiptChoices } from '$mgmt/other-receipts/api';
	import { otherReceiptText as text } from '$mgmt/text';

	let rows = $state<Receipt[]>([]);
	let choices = $state<ReceiptChoices>({ cash_accounts: [], income_accounts: [] });
	let nextToken = $state('');
	let loading = $state(true);
	let problem = $state('');
	let request = 0;


	const canRecord = $derived(account.permissions.has('other_receipt.record'));
	const nameOf = (list: { id: string; name: string }[], id: string): string => list.find((item) => item.id === id)?.name ?? '';
	const columns: Column<Receipt>[] = [
		{ key: 'date', label: text.date, value: (row) => formatDate(row.received_on), align: 'left' },
		{ key: 'memo', label: text.memo, value: (row) => (row.voided ? `${row.description} (${text.voidedRow})` : row.description), align: 'left' },
		{ key: 'income', label: text.incomeAccount, value: (row) => nameOf(choices.income_accounts, row.income_account_id), align: 'left' },
		{ key: 'cash', label: text.cashAccount, value: (row) => nameOf(choices.cash_accounts, row.cash_account_id), align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'line-through text-brand-muted' : 'font-semibold') }
	];

	const voided = voidedFilter('receipts');
	const filters = pageFilters({ month: false, extra: [voided.filter] });

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (!more) loading = true;
		problem = '';
		try {
			const [page, options] = await Promise.all([otherReceiptsApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null, voided.included), more ? Promise.resolve(choices) : otherReceiptsApi.choices()]);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.receipts] : page.receipts;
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
		{#if canRecord}<Button label={text.add} icon="plus" variant="primary" href="/penerimaan-lain/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noReceipts}</p>
			{#if canRecord}<p class="mt-1 text-sm text-brand-muted">{text.noReceiptsHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.otherReceipts}>
			<DataTable unit="penerimaan" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/penerimaan-lain/${row.id}`)} />
		</ListCard>
	{/if}
</div>

