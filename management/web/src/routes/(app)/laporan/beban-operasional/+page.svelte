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
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatPercentOrDash, formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type ExpenseDetail, type ExpenseRow, type OperatingExpenses } from '$mgmt/reports/api';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<OperatingExpenses | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const columns: Column<ExpenseRow>[] = [
		{ key: 'account', label: text.expenseAccount, value: (row) => row.name, align: 'left' },
		{ key: 'amount', label: text.expenseAmount, value: (row) => formatRupiah(row.amount), align: 'right', class: () => 'font-semibold' },
		{ key: 'previous', label: text.previousPeriod, value: (row) => formatRupiah(row.previous_amount), align: 'right' },
		{ key: 'share', label: text.expenseShare, value: (row) => formatPercentOrDash(row.share_percent), align: 'right' },
		{ key: 'sales', label: text.ofSales, value: (row) => formatPercentOrDash(row.sales_percent), align: 'right' }
	];

	const detailColumns: Column<ExpenseDetail>[] = [
		{ key: 'memo', label: text.detailMemo, value: (row) => row.memo, align: 'left' },
		{ key: 'entries', label: text.detailEntries, value: (row) => String(row.entries), align: 'right' },
		{ key: 'amount', label: text.detailAmount, value: (row) => formatRupiah(row.amount), align: 'right', class: () => 'font-semibold' }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.operatingExpenses(ledgerFilter.range);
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

<PageHeader title={text.operatingExpensesReport} description={text.operatingExpensesDescription}>
	{#snippet actions()}
		{#if account.permissions.has('operating_expense.record')}<Button label={text.recordExpense} icon="plus" href="/pengeluaran/baru" />{/if}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportOperatingExpenses(ledgerFilter.range, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data && data.rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noOperatingExpenses}</p>
			<p class="mt-1 text-sm text-brand-muted">{text.noOperatingExpensesHint}</p>
		</Card>
	{:else if data}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<SummaryCard label={text.expenseTotal} caption={format(text.expenseTotalCaption, { amount: formatRupiah(data.previous_total) })} value={formatRupiah(data.total)} icon="receipt" accent="plain" />
			<SummaryCard label={text.expenseOfSales} caption={format(text.expenseOfSalesCaption, { amount: formatRupiah(data.sales) })} value={formatPercentOrDash(data.sales_percent)} icon="percentage" accent="plain" />
		</div>
		<Card padded={false} class={loading ? 'opacity-60' : ''}>
			<DataTable {columns} rows={data.rows} rowKey={(row) => row.account_id} onopen={(row) => void goto(`/pembukuan/buku-besar?akun=${row.account_id}`)} />
		</Card>
		{#if data.other_details.length > 0}
			<div>
				<h2 class="text-base font-semibold text-brand-ink">{text.otherDetailsTitle}</h2>
				<p class="mt-1 mb-3 text-sm text-brand-muted">{text.otherDetailsHint}</p>
				<Card padded={false} class={loading ? 'opacity-60' : ''}>
					<DataTable columns={detailColumns} rows={data.other_details} rowKey={(row) => row.memo} />
				</Card>
			</div>
		{/if}
	{/if}
</div>
