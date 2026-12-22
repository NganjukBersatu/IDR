<script lang="ts">
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { listTitles } from '$mgmt/text';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters, voidedFilter } from '$mgmt/ledger/page-filters.svelte';
	import { goto } from '$app/navigation';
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
	import { loansApi, type Loan } from '$mgmt/loans/api';
	import { loanStatus } from '$mgmt/loans/loan-status';
	import { loanText as text } from '$mgmt/text';

	let rows = $state<Loan[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;


	const canRecord = $derived(account.permissions.has('ledger.record'));
	const outlets = $derived(account.me?.outlets ?? []);
	const columns: Column<Loan>[] = [
		{ key: 'lender', label: text.lender, value: (row) => row.lender, align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => outlets.find((outlet) => outlet.id === row.outlet_id)?.name ?? '', align: 'left' },
		{ key: 'due', label: text.dueOn, value: (row) => (row.due_on ? formatDate(row.due_on) : text.noDueDate), align: 'left' },
		{ key: 'status', label: text.status, value: (row) => loanStatus(row).label, align: 'left', class: (row) => (loanStatus(row).danger ? 'font-semibold text-danger-700' : '') },
		{ key: 'principal', label: text.principal, value: (row) => formatRupiah(row.principal), align: 'right' },
		{ key: 'remaining', label: text.remaining, value: (row) => (row.voided ? '-' : formatRupiah(row.remaining)), align: 'right', class: () => 'font-semibold' }
	];

	const voided = voidedFilter('loans');
	const filters = pageFilters({ month: false, extra: [voided.filter] });

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await loansApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null, voided.included);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.loans] : page.loans;
			nextToken = page.next_page_token;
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
		{#if canRecord}<Button label={text.add} icon="plus" variant="primary" href="/pinjaman/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noLoans}</p>
			{#if canRecord}<p class="mt-1 text-sm text-brand-muted">{text.noLoansHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.loans}>
			<DataTable unit="pinjaman" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/pinjaman/${row.id}`)} />
		</ListCard>
	{/if}
</div>

