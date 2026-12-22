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
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type AccountBalance, type LoanDebt, type Obligations, type SupplierDebt } from '$mgmt/reports/api';
	import { obligationText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<Obligations | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const ledgerHref = (accountId: string): string => `/pembukuan/buku-besar?akun=${accountId}`;
	const liabilityHref = (row: AccountBalance): string => {
		if (row.system_key === 'salary_payable') return '/penggajian';
		if (row.system_key === 'tax_payable') return '/pajak';
		return ledgerHref(row.account_id);
	};

	const supplierColumns: Column<SupplierDebt>[] = [
		{ key: 'party', label: text.party, value: (row) => row.name ?? text.noSupplier, align: 'left' },
		{ key: 'count', label: text.billCount, value: (row) => String(row.open_count), align: 'right' },
		{ key: 'remaining', label: text.remaining, value: (row) => formatRupiah(row.remaining), align: 'right', class: () => 'font-semibold' },
		{ key: 'overdue', label: text.overdue, value: (row) => formatRupiah(row.overdue), align: 'right', class: (row) => (Number(row.overdue) > 0 ? 'text-danger-700' : '') },
		{ key: 'due', label: text.nearestDue, value: (row) => (row.nearest_due ? formatDate(row.nearest_due) : text.noDueDate), align: 'right' }
	];
	const loanColumns: Column<LoanDebt>[] = [
		{ key: 'party', label: text.party, value: (row) => row.lender, align: 'left' },
		{ key: 'remaining', label: text.remaining, value: (row) => formatRupiah(row.remaining), align: 'right', class: () => 'font-semibold' },
		{ key: 'due', label: text.dueOn, value: (row) => (row.due_on ? formatDate(row.due_on) : text.noDueDate), align: 'right', class: (row) => (row.overdue ? 'text-danger-700' : '') }
	];
	const balanceColumns: Column<AccountBalance>[] = [
		{ key: 'account', label: text.account, value: (row) => row.name, align: 'left' },
		{ key: 'amount', label: text.balance, value: (row) => formatRupiah(row.amount), align: 'right', class: () => 'font-semibold' }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await reportApi.obligations(ledgerFilter.range.outlet_id ?? null);
			if (mine === request) data = result;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void ledgerFilter.range.outlet_id;
		void load();
	});

	const filters = pageFilters({ month: false });

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => reportApi.exportObligations(ledgerFilter.range.outlet_id ?? null, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-3">
			<SummaryCard label={text.totalDebt} caption={text.totalDebtCaption} value={formatRupiah(data.total_debt)} icon="file-invoice" accent="plain" />
			<SummaryCard label={text.totalOverdue} caption={text.totalOverdueCaption} value={formatRupiah(data.total_overdue)} icon="alert-triangle" accent={Number(data.total_overdue) > 0 ? 'red' : 'plain'} />
			<SummaryCard label={text.totalReceivable} caption={text.totalReceivableCaption} value={formatRupiah(data.total_receivable)} icon="cash" accent="plain" />
		</div>
		<div class={loading ? 'opacity-60' : ''}>
			<h2 class="text-lg font-semibold">{text.debtSection}</h2>
			<div class="mt-3 flex flex-col gap-4">
				<Card padded={false}>
					<CardHeader title={text.suppliersTitle} divided />
					{#if data.suppliers.length === 0}
						<p class="p-4 text-sm text-brand-muted">{text.noSuppliers}</p>
					{:else}
						<DataTable columns={supplierColumns} rows={data.suppliers} rowKey={(row) => row.supplier_id ?? 'none'} onopen={() => void goto('/tagihan')} />
					{/if}
				</Card>
				<Card padded={false}>
					<CardHeader title={text.loansTitle} divided />
					{#if data.loans.length === 0}
						<p class="p-4 text-sm text-brand-muted">{text.noLoans}</p>
					{:else}
						<DataTable columns={loanColumns} rows={data.loans} rowKey={(row) => row.loan_id} onopen={(row) => void goto(`/pinjaman/${row.loan_id}`)} />
					{/if}
				</Card>
				<Card padded={false}>
					<CardHeader title={text.otherDebtTitle} divided />
					{#if data.liabilities.length === 0}
						<p class="p-4 text-sm text-brand-muted">{text.noOtherDebt}</p>
					{:else}
						<DataTable columns={balanceColumns} rows={data.liabilities} rowKey={(row) => row.account_id} onopen={(row) => void goto(liabilityHref(row))} />
					{/if}
				</Card>
			</div>
			<h2 class="mt-8 text-lg font-semibold">{text.receivableSection}</h2>
			<div class="mt-3">
				<Card padded={false}>
					{#if data.receivables.length === 0}
						<p class="p-4 text-sm text-brand-muted">{text.noReceivables}</p>
					{:else}
						<DataTable columns={balanceColumns} rows={data.receivables} rowKey={(row) => row.account_id} onopen={(row) => void goto(ledgerHref(row.account_id))} />
						<p class="border-t border-brand-tint p-4 text-sm text-brand-muted">{text.receivableNote}</p>
					{/if}
				</Card>
			</div>
		</div>
	{/if}
</div>
