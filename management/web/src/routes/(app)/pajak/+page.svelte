<script lang="ts">
	import { goto } from '$app/navigation';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate, formatMonthYear, todayIso } from '$lib/date/range';
	import { formatPercentOrDash, formatRupiah } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import TaxSimulation from '$mgmt/sales-tax/TaxSimulation.svelte';
	import { salesTaxApi, type TaxPayment, type TaxPeriod, type TaxYear } from '$mgmt/sales-tax/api';
	import { taxText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	const YEARS_BACK = 5;

	const thisYear = Number(todayIso().slice(0, 4));
	const years = Array.from({ length: YEARS_BACK }, (_, offset) => ({ value: String(thisYear - offset), label: String(thisYear - offset) }));

	let year = $state(String(thisYear));
	let data = $state<TaxYear | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	let payments = $state<TaxPayment[]>([]);
	let nextToken = $state('');
	let paymentsLoading = $state(true);
	let paymentsProblem = $state('');
	let loadingMore = $state(false);
	let paymentsRequest = 0;

	let cashAccounts = $state<CashAccount[]>([]);


	const canManage = $derived(account.permissions.has('tax.manage'));
	const outlets = $derived(account.me?.outlets ?? []);
	const outletName = (id: string): string => outlets.find((outlet) => outlet.id === id)?.name ?? '';
	const cashName = (id: string): string => cashAccounts.find((item) => item.id === id)?.name ?? '';
	const current = $derived(data?.periods.find((period) => period.in_progress) ?? null);
	const active = (period: TaxPeriod): boolean => [period.sales, period.service_charges, period.tax_collected, period.tax_paid].some((amount) => Number(amount) !== 0);
	// Bulan kosong sebelum penjualan pertama disembunyikan; masa terbaru di atas, sama dengan urutan riwayat setoran.
	const periods = $derived.by(() => {
		const all = data?.periods ?? [];
		const firstActive = all.findIndex(active);
		return firstActive === -1 ? [] : all.slice(firstActive).reverse();
	});
	const hasSales = $derived(periods.length > 0);

	const periodColumns: Column<TaxPeriod>[] = [
			{ key: 'period', label: text.period, value: (row) => formatMonthYear(row.tax_period), align: 'left' },
			{ key: 'sales', label: text.sales, value: (row) => formatRupiah(row.sales), align: 'right' },
			{ key: 'service', label: text.serviceCharges, value: (row) => formatRupiah(row.service_charges), align: 'right' },
			{ key: 'collected', label: text.collected, value: (row) => formatRupiah(row.tax_collected), align: 'right' },
			{ key: 'rate', label: text.effectiveRate, value: (row) => formatPercentOrDash(row.effective_percent), align: 'right' },
			{ key: 'paid', label: text.paid, value: (row) => formatRupiah(row.tax_paid), align: 'right' },
			{ key: 'remaining', label: text.remaining, value: (row) => formatRupiah(row.tax_unpaid), align: 'right', class: (row) => (Number(row.tax_unpaid) > 0 ? 'font-semibold' : '') }
	];

	const paymentColumns: Column<TaxPayment>[] = [
		{ key: 'paid_on', label: text.paidOn, value: (row) => (row.voided ? `${formatDate(row.paid_on)} (${text.voided})` : formatDate(row.paid_on)), align: 'left' },
		{ key: 'period', label: text.period, value: (row) => formatMonthYear(row.tax_period), align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => outletName(row.outlet_id), align: 'left' },
		{ key: 'from', label: text.paidFrom, value: (row) => cashName(row.cash_account_id), align: 'left' },
		{ key: 'reference', label: text.reference, value: (row) => row.reference ?? '', align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'text-brand-muted line-through' : '') }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const result = await salesTaxApi.periods(Number(year), ledgerFilter.range.outlet_id);
			if (mine === request) data = result;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	async function loadPayments(more = false): Promise<void> {
		const mine = ++paymentsRequest;
		if (more) loadingMore = true;
		else paymentsLoading = true;
		paymentsProblem = '';
		try {
			const page = await salesTaxApi.payments(ledgerFilter.range.outlet_id, more ? nextToken : null);
			if (mine !== paymentsRequest) return;
			payments = more ? [...payments, ...page.payments] : page.payments;
			nextToken = page.next_page_token;
		} catch (error) {
			if (mine === paymentsRequest) paymentsProblem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === paymentsRequest) {
				paymentsLoading = false;
				loadingMore = false;
			}
		}
	}

	async function loadCashAccounts(): Promise<void> {
		try {
			cashAccounts = await ledgerApi.cashAccounts();
		} catch (error) {
			paymentsProblem = userMessage(error, text.loadFailed);
		}
	}


	$effect(() => {
		void year;
		void ledgerFilter.range.outlet_id;
		void load();
	});

	$effect(() => {
		void ledgerFilter.range.outlet_id;
		void loadPayments();
	});

	$effect(() => {
		void loadCashAccounts();
	});

	const filters = pageFilters({ month: false, extra: [{ key: 'tax-year', label: text.year, options: years, empty: String(thisYear), read: () => year, write: (value) => (year = value) }] });

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canManage}<Button label={text.record} icon="plus" variant="primary" href="/pajak/setor" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={4} /></Card>
	{:else if data}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<SummaryCard label={text.unpaid} caption={text.unpaidCaption} value={formatRupiah(data.unpaid_balance)} icon="receipt-tax" accent={Number(data.unpaid_balance) > 0 ? 'amber' : 'plain'} />
			{#if current?.projected_tax}
				<SummaryCard label={text.projected} caption={text.projectedCaption} value={formatRupiah(current.projected_tax)} icon="calendar-stats" accent="plain" />
			{/if}
		</div>
		<Card padded={false}>
			<CardHeader title={text.periods} description={text.periodsDescription} divided />
			{#if hasSales}
				<DataTable columns={periodColumns} rows={periods} rowKey={(row) => row.tax_period} {loading}>
					{#snippet first(row)}<span class="inline-flex flex-wrap items-center gap-2">{formatMonthYear(row.tax_period)}{#if row.in_progress}<Badge tone="info">{text.inProgress}</Badge>{/if}</span>{/snippet}
				</DataTable>
			{:else}
				<div class="p-4">
					<p class="text-base font-semibold">{text.noPeriods}</p>
					<p class="mt-1 text-sm text-brand-muted">{text.noPeriodsHint}</p>
				</div>
			{/if}
		</Card>
	{/if}

	<TaxSimulation />

	<Card padded={false}>
		<CardHeader title={text.payments} description={text.paymentsDescription} divided />
		{#if paymentsProblem}
			<div class="p-4">
				<Banner tone="danger" icon="alert-triangle">{paymentsProblem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void loadPayments()} />{/snippet}</Banner>
			</div>
		{:else if !paymentsLoading && payments.length === 0}
			<p class="p-4 text-base text-brand-muted">{text.noPayments}</p>
		{:else}
			<DataTable unit="setoran" more={!!nextToken} onmore={() => loadPayments(true)} columns={paymentColumns} rows={payments} rowKey={(row) => row.id} loading={paymentsLoading} onopen={(row) => void goto(`/pajak/setoran/${row.id}`)} />
		{/if}
	</Card>
</div>

