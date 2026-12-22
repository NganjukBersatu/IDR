<script lang="ts">
	import ExportButton from '$mgmt/reports/ExportButton.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate, formatMonthYear, shiftDays } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { projectionApi, type Assumptions, type OutletFigures, type ProfitProjection, type ProjectedMonth, type WeekdayFigures } from '$mgmt/projections/api';
	import { profitProjectionText as text, reportText, weekdayText } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	const HORIZONS = [3, 6, 12];
	const PERCENT_PATTERN = /^-?\d{1,4}([.,]\d{1,2})?$/;
	const AMOUNT_PATTERN = /^-?\d{1,12}$/;
	const NEUTRAL: Assumptions = { sales_change_percent: '0', cost_of_sales_change_percent: '0', payroll_change_percent: '0', fixed_cost_change: '0' };

	let months = $state('3');
	let draft = $state<Assumptions>({ ...NEUTRAL });
	let applied = $state<Assumptions>({ ...NEUTRAL });
	let errors = $state<Record<string, string>>({});
	let data = $state<ProfitProjection | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const danger = (loss: boolean): string => (loss ? 'font-semibold text-danger-700' : 'font-semibold');
	const outletName = (outletId: string): string => account.me?.outlets.find((outlet) => outlet.id === outletId)?.name ?? '';
	const monthColumns: Column<ProjectedMonth>[] = [
		{ key: 'month', label: text.month, value: (row) => formatMonthYear(row.month), align: 'left' },
		{ key: 'sales', label: text.sales, value: (row) => formatRupiah(row.sales), align: 'right' },
		{ key: 'variable', label: text.variableCosts, value: (row) => formatRupiah(row.variable_costs), align: 'right' },
		{ key: 'payroll', label: text.payroll, value: (row) => formatRupiah(row.payroll), align: 'right' },
		{ key: 'fixed', label: text.otherFixed, value: (row) => formatRupiah(row.other_fixed_costs), align: 'right' },
		{ key: 'other', label: text.otherNet, value: (row) => formatRupiah(row.other_net), align: 'right' },
		{ key: 'profit', label: text.netProfit, value: (row) => formatRupiah(row.net_profit), align: 'right', class: (row) => danger(row.loss) }
	];
	const weekdayColumns: Column<WeekdayFigures>[] = [
		{ key: 'day', label: text.weekday, value: (row) => weekdayText[row.weekday] ?? '', align: 'left' },
		{ key: 'sales', label: text.averageSales, value: (row) => formatRupiah(row.average_sales), align: 'right' },
		{ key: 'profit', label: text.averageProfit, value: (row) => formatRupiah(row.average_profit), align: 'right', class: (row) => danger(row.loss) }
	];
	const outletColumns: Column<OutletFigures>[] = [
		{ key: 'outlet', label: text.branch, value: (row) => outletName(row.outlet_id), align: 'left' },
		{ key: 'sales', label: text.averageSales, value: (row) => formatRupiah(row.average_sales), align: 'right' },
		{ key: 'profit', label: text.averageNetProfit, value: (row) => formatRupiah(row.average_net_profit), align: 'right', class: (row) => danger(row.loss) }
	];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const found = await projectionApi.profit(Number(months), ledgerFilter.range.outlet_id ?? null, applied);
			if (mine === request) data = found;
		} catch (error) {
			if (mine === request) problem = userMessage(error, reportText.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	function percentValid(value: string): boolean {
		const number = Number(value.replace(',', '.'));
		return PERCENT_PATTERN.test(value) && number >= -100 && number <= 1000;
	}

	function apply(): void {
		const cleaned: Assumptions = {
			sales_change_percent: draft.sales_change_percent.trim() || '0',
			cost_of_sales_change_percent: draft.cost_of_sales_change_percent.trim() || '0',
			payroll_change_percent: draft.payroll_change_percent.trim() || '0',
			fixed_cost_change: draft.fixed_cost_change.trim().replace(/\./g, '') || '0'
		};
		const found: Record<string, string> = {};
		for (const key of ['sales_change_percent', 'cost_of_sales_change_percent', 'payroll_change_percent'] as const) {
			if (!percentValid(cleaned[key])) found[key] = text.percentInvalid;
		}
		if (!AMOUNT_PATTERN.test(cleaned.fixed_cost_change)) found.fixed_cost_change = text.amountInvalid;
		errors = found;
		if (Object.keys(found).length > 0) return;
		applied = {
			sales_change_percent: cleaned.sales_change_percent.replace(',', '.'),
			cost_of_sales_change_percent: cleaned.cost_of_sales_change_percent.replace(',', '.'),
			payroll_change_percent: cleaned.payroll_change_percent.replace(',', '.'),
			fixed_cost_change: cleaned.fixed_cost_change
		};
	}

	function reset(): void {
		draft = { ...NEUTRAL };
		errors = {};
		applied = { ...NEUTRAL };
	}

	$effect(() => {
		void months;
		void applied;
		void ledgerFilter.range.outlet_id;
		void load();
	});

	const filters = pageFilters({ month: false, extra: [{ key: 'proyeksi-laba-horizon', label: text.horizon, options: HORIZONS.map((count) => ({ value: String(count), label: format(text.months, { count: String(count) }) })), empty: '3', read: () => months, write: (value) => (months = value) }] });

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => projectionApi.exportProfit(Number(months), ledgerFilter.range.outlet_id ?? null, applied, fileFormat)} disabled={loading || problem !== ''} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	<Card>
		<CardHeader title={text.assumptions} description={text.assumptionsDescription} />
		<div class="mt-4 grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<TextField label={text.salesChange} bind:value={draft.sales_change_percent} inputmode="decimal" error={errors.sales_change_percent} maxlength={8} />
			<TextField label={text.costChange} bind:value={draft.cost_of_sales_change_percent} inputmode="decimal" error={errors.cost_of_sales_change_percent} maxlength={8} />
			<TextField label={text.payrollChange} bind:value={draft.payroll_change_percent} inputmode="decimal" error={errors.payroll_change_percent} maxlength={8} />
			<TextField label={text.fixedCostChange} bind:value={draft.fixed_cost_change} hint={text.fixedCostChangeHint} error={errors.fixed_cost_change} maxlength={16} />
		</div>
		<div class="mt-4 flex flex-wrap gap-2">
			<Button label={text.apply} icon="calculator" variant="primary" loading={loading} onclick={apply} />
			<Button label={text.reset} icon="arrow-back-up" variant="tertiary" onclick={reset} />
		</div>
	</Card>
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={reportText.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={6} /></Card>
	{:else if data && (data.base === null || data.base_start === null || data.base_end === null)}
		<Banner tone="info" icon="info-circle">{format(text.historyNeeded, { days: String(data.days_needed) })}</Banner>
	{:else if data && data.base && data.base_start && data.base_end}
		<p class="text-base">{format(text.base, { count: String(data.base_months), start: formatDate(data.base_start), end: formatDate(shiftDays(data.base_end, -1)) })}</p>
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-3">
			<SummaryCard label={text.monthlyProfit} caption={text.monthlyProfitCaption} value={formatRupiah(data.base.net_profit)} icon="report-money" accent={Number(data.base.net_profit) < 0 ? 'red' : 'plain'} />
			{#if data.break_even_monthly_sales && data.break_even_daily_sales}
				<SummaryCard label={text.breakEvenMonthly} caption={text.breakEvenCaption} value={formatRupiah(data.break_even_monthly_sales)} icon="scale" accent="plain" />
				<SummaryCard label={text.breakEvenDaily} caption={text.breakEvenCaption} value={formatRupiah(data.break_even_daily_sales)} icon="calendar-stats" accent="plain" />
			{/if}
		</div>
		{#if Number(data.base.sales) === 0}<Banner tone="warning" icon="alert-triangle">{text.noBaseSales}</Banner>{/if}
		{#if !data.break_even_monthly_sales}<Banner tone="warning" icon="alert-triangle">{text.noBreakEven}</Banner>{/if}
		<Card padded={false}>
			<CardHeader title={text.monthsTitle} divided />
			<DataTable columns={monthColumns} rows={data.months} rowKey={(row) => row.month} {loading} />
		</Card>
		{#if data.weekdays.length > 0}
			<Card padded={false}>
				<CardHeader title={text.weekdaysTitle} description={text.weekdaysDescription} divided />
				<DataTable columns={weekdayColumns} rows={data.weekdays} rowKey={(row) => String(row.weekday)} {loading} />
			</Card>
		{/if}
		{#if data.outlets.length > 0}
			<Card padded={false}>
				<CardHeader title={text.outletsTitle} divided />
				<DataTable columns={outletColumns} rows={data.outlets} rowKey={(row) => row.outlet_id} {loading} />
			</Card>
		{/if}
		<p class="text-sm text-brand-muted">{text.estimateNote}</p>
	{/if}
</div>
