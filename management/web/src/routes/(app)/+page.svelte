<script lang="ts">
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { formatDateTime } from '$lib/format/datetime';
	import { format } from '$lib/text/format';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { projectionApi, type CashProjection, type ProfitProjection } from '$mgmt/projections/api';
	import { reportApi, type BusinessSummary, type Dashboard, type Obligations, type SetupStep } from '$mgmt/reports/api';
	import DashboardCharts from '$mgmt/reports/DashboardCharts.svelte';
	import Statement, { type StatementLine } from '$mgmt/reports/Statement.svelte';
	import { managementText, reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let data = $state<BusinessSummary | null>(null);
	let charts = $state<{ figures: Dashboard; cash: CashProjection; profit: ProfitProjection; owed: Obligations } | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let steps = $state<SetupStep[]>([]);
	let request = 0;

	const payback = $derived.by((): { value: string; caption: string } => {
		if (!data) return { value: '', caption: '' };
		if (data.payback_months !== null && Number(data.payback_months) === 0) return { value: text.paybackDone, caption: format(text.paybackCaption, { count: data.average_months }) };
		if (data.payback_months !== null) {
			// Dibulatkan ke atas supaya perkiraan tidak terlalu cepat.
			const months = Math.ceil(Number(data.payback_months));
			return { value: format(text.paybackValue, { count: months }), caption: format(text.paybackCaption, { count: data.average_months }) };
		}
		return { value: text.notAvailable, caption: data.average_months === 0 ? text.paybackWaiting : text.paybackNotPositive };
	});

	const investment = $derived.by((): StatementLine[] => {
		if (!data) return [];
		const lines: StatementLine[] = [
			{ key: 'capital', label: text.paidInCapital, level: 'row', amount: data.paid_in_capital },
			{ key: 'loans', label: text.loans, level: 'row', amount: data.loans },
			{ key: 'investment', label: text.totalInvestment, level: 'subtotal', amount: data.total_investment },
			{ key: 'capex', label: text.capitalExpenditure, level: 'row', amount: data.capital_expenditure },
			{ key: 'pre-operating', label: text.preOperatingCosts, level: 'row', amount: data.pre_operating_costs }
		];
		if (data.average_operating_cash_flow !== null) {
			lines.push({ key: 'average', label: text.averageOperatingCash, level: 'row', amount: data.average_operating_cash_flow });
		}
		lines.push({ key: 'unrecovered', label: text.unrecoveredInvestment, level: 'result', amount: data.unrecovered_investment });
		return lines;
	});

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const outletId = ledgerFilter.range.outlet_id;
			const unchanged = { sales_change_percent: '0', cost_of_sales_change_percent: '0', payroll_change_percent: '0', fixed_cost_change: '0' };
			const [result, pending, figures, cash, profit, owed] = await Promise.all([
				reportApi.summary(outletId),
				reportApi.setupSteps(outletId),
				reportApi.dashboard(outletId),
				projectionApi.cash(8, outletId),
				projectionApi.profit(3, outletId, unchanged),
				reportApi.obligations(outletId)
			]);
			if (mine === request) {
				data = result;
				steps = pending;
				charts = { figures, cash, profit, owed };
			}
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

<PageHeader title={managementText.overview} description={managementText.overviewDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={4} /></Card>
	{:else if data}
		{#if Number(data.goods_received_unbilled) > 0}
			<Banner tone="warning" icon="file-invoice">{format(text.unbilledGoods, { amount: formatRupiah(data.goods_received_unbilled) })}</Banner>
		{/if}
		{#if charts && !charts.figures.synced_at}
			<Banner tone="warning" icon="refresh">{text.dataNeverSynced}{#snippet action()}<Button label={text.openStores} href="/usaha" />{/snippet}</Banner>
		{/if}
		<p class="text-sm text-brand-muted">
			{format(text.summaryOn, { date: formatDate(data.on) })}
			{#if charts?.figures.synced_at}{format(text.dataSynced, { time: formatDateTime(charts.figures.synced_at) })}{/if}
		</p>
		{#if charts}
			<div class="flex flex-col gap-6 {loading ? 'opacity-60' : ''}">
				<DashboardCharts summary={data} data={charts.figures} cash={charts.cash} profit={charts.profit} owed={charts.owed} />
			</div>
		{/if}
		{#if steps.length > 0}
			<Card>
				<CardHeader title={text.setupTitle} description={text.setupDescription} divided />
				<ul class="flex flex-col divide-y divide-brand-tint">
					{#each steps as step (step.key)}
						{@const info = text.setupSteps[step.key]}
						<li class="flex items-center justify-between gap-4 py-3">
							<div>
								<p class="text-base font-semibold">{info.title}</p>
								<p class="text-sm text-brand-muted">{format(info.body, { count: step.count })}</p>
							</div>
							<Button label={text.setupOpen} href={info.href} />
						</li>
					{/each}
				</ul>
			</Card>
		{/if}
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<a href="/pajak" class="block rounded-lg">
				<SummaryCard label={text.taxReserve} caption={text.taxReserveCaption} value={formatRupiah(data.tax_reserve)} icon="receipt-tax" accent={Number(data.tax_reserve) > 0 ? 'amber' : 'plain'} class="h-full hover:border-brand" />
			</a>
			<SummaryCard label={text.payback} caption={payback.caption} value={payback.value} icon="hourglass" accent="plain" class="h-full" />
		</div>
		<Card>
			<CardHeader title={text.investment} description={text.investmentDescription} />
			<Statement lines={investment} caption={text.investment} />
		</Card>
	{/if}
</div>
