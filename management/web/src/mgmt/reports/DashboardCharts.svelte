<script lang="ts">
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import FigureList from '$lib/components/card/FigureList.svelte';
	import SummaryBadge from '$lib/components/card/SummaryBadge.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import SeriesChart from '$lib/components/chart/SeriesChart.svelte';
	import ShareBar from '$lib/components/chart/ShareBar.svelte';
	import { chartInk, chartPalette } from '$lib/charts/theme';
	import { formatDate, formatDayMonth, formatMonthYear } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import DonutChart from '$mgmt/chart/DonutChart.svelte';
	import WaterfallChart from '$mgmt/chart/WaterfallChart.svelte';
	import Sparkline from '$lib/components/chart/Sparkline.svelte';
	import type { CashProjection, ProfitProjection } from '$mgmt/projections/api';
	import type { BusinessSummary, Dashboard, Holding, MonthFigures, Obligations } from '$mgmt/reports/api';
	import { profitAndLossLines } from '$mgmt/reports/lines';
	import Statement from '$mgmt/reports/Statement.svelte';
	import { reportText as text } from '$mgmt/text';

	let { summary, data, cash, profit, owed }: { summary: BusinessSummary; data: Dashboard; cash: CashProjection; profit: ProfitProjection; owed: Obligations } = $props();

	const colors = chartPalette();
	const current = $derived(data.months.at(-1));
	const previous = $derived(data.last_month_to_date);
	const money = (value: number): string => formatRupiah(String(value));
	const percent = (value: number): string => `${Math.round(value)}%`;

	const gross = (row: MonthFigures): number => Number(row.revenue) - Number(row.cost_of_sales);
	const expenses = (row: MonthFigures): number => Number(row.operating_expenses) + Number(row.other_expenses);
	// Margin tanpa pendapatan tidak bermakna, jadi ditampilkan nol.
	const share = (part: number, row: MonthFigures): number => (Number(row.revenue) > 0 ? (part / Number(row.revenue)) * 100 : 0);

	// Garis perkiraan mulai dari bulan selesai terakhir, supaya tidak menimpa batang bulan-bulan sebelumnya.
	const trend = $derived.by(() => {
		const [thisMonth, ...later] = profit.months;
		const past = data.months.map((row, index) => {
			const actual = Number(row.net_profit);
			const running = index === data.months.length - 1 && thisMonth !== undefined;
			const anchor = index === data.months.length - 2;
			return { label: formatMonthYear(row.month), actual, estimate: running ? Number(data.month_end?.net_profit ?? thisMonth.net_profit) : anchor ? actual : Number.NaN };
		});
		return [...past, ...later.map((row) => ({ label: format(text.forecastMonth, { month: formatMonthYear(row.month) }), actual: 0, estimate: Number(row.net_profit) }))];
	});
	const cashIn = $derived(data.cash_months.reduce((sum, row) => sum + Number(row.inflow), 0));
	const cashOut = $derived(data.cash_months.reduce((sum, row) => sum + Number(row.outflow), 0));
	const dueWeeks = $derived(cash.weeks.some((week) => Number(week.known_obligations) > 0));
	const trendHint = $derived(profit.months.length > 0 ? format(text.trendForecastHint, { count: profit.base_months }) : format(text.trendWaitingHint, { count: profit.days_needed }));

	const leakNow = $derived(data.leaks.reduce((sum, row) => sum + Number(row.this_month), 0));
	const leakBefore = $derived(data.leaks.reduce((sum, row) => sum + Number(row.last_month), 0));

	const figures = $derived.by(() => {
		if (!current) return [];
		const estimate = data.month_end;
		const shortfall = cash.first_shortfall_week;
		const debt = Number(data.total_liabilities);
		const left = Number(summary.cash) - debt;
		const net = Number(current.net_profit);
		const hasAssets = Number(data.fixed_assets.cost) > 0;
		const netNote = format(text.netNote, { gross: money(gross(current)), percent: percent(share(net, current)) });
		const receivable = Number(owed.total_receivable);
		const overdue = Number(owed.total_overdue);
		const nearest = [...owed.suppliers.map((row) => row.nearest_due), ...owed.loans.map((row) => row.due_on)].filter((due): due is string => due !== null).sort()[0];
		const debtNote = overdue > 0 ? format(text.debtOverdue, { amount: money(overdue) }) : nearest ? format(text.debtNearest, { date: formatDate(nearest) }) : '';
		const cards = [
			{
				key: 'cash',
				label: text.cash,
				value: signed(Number(summary.cash)),
				caption: shortfall ? format(text.shortfallFrom, { date: formatDate(shortfall) }) : Number(summary.cash) === 0 ? text.cashNone : format(text.cashSafe, { count: cash.weeks.length }),
				note: receivable > 0 ? format(text.receivableNote, { amount: money(receivable) }) : '',
				badge: '',
				icon: 'wallet',
				accent: shortfall ? ('red' as const) : ('primary' as const),
				href: '/laporan/arus-kas'
			},
			{
				key: 'debt',
				label: debt > 0 ? text.debtTitle : text.debtNoneTitle,
				value: signed(-debt),
				caption: debt > 0 ? text.owedHint : text.debtNone,
				note: debtNote,
				badge: '',
				icon: debt > 0 ? 'receipt' : 'circle-check',
				accent: debt > 0 ? ('red' as const) : ('plain' as const),
				href: '/hutang-piutang'
			},
			// Tanpa utang, sisanya sama dengan kas sehingga kartunya tidak ditampilkan.
			...(debt > 0
				? [
						{
							key: 'enough',
							label: text.enoughTitle,
							value: signed(left),
							caption: left >= 0 ? text.enoughYes : text.enoughNo,
							note: '',
							badge: '',
							icon: left >= 0 ? 'circle-check' : 'alert-triangle',
							accent: left >= 0 ? ('ink' as const) : ('red' as const),
							href: '/laporan/posisi-keuangan'
						}
					]
				: []),
			{
				key: 'net',
				label: net < 0 ? text.netLossThisMonth : text.netProfitThisMonth,
				value: signed(Number(summary.net_profit_this_month)),
				caption: text.againstLastMonth,
				note: estimate ? `${netNote} ${format(text.monthEndEstimate, { amount: formatRupiah(estimate.net_profit) })}` : netNote,
				badge: change(net, Number(previous.net_profit)),
				icon: net < 0 ? 'trending-down' : 'chart-line',
				accent: net < 0 ? ('red' as const) : ('plain' as const),
				href: '/laporan/laba-rugi'
			},
			{
				key: 'leak',
				label: text.leakTitle,
				value: signed(-leakNow),
				caption: leakNow > 0 ? format(text.leakShare, { percent: percent(share(leakNow, current)) }) : text.leakNone,
				note: format(text.leakBefore, { amount: money(leakBefore) }),
				badge: change(leakNow, leakBefore),
				icon: 'alert-triangle',
				accent: leakNow > 0 ? ('red' as const) : ('plain' as const),
				href: '/laporan/laba-rugi'
			},
			{
				key: 'assets',
				label: text.assetValue,
				value: money(Number(data.fixed_assets.book_value)),
				caption: hasAssets ? format(text.assetDepreciated, { amount: money(Number(data.fixed_assets.depreciated)) }) : text.assetNone,
				note: hasAssets ? format(text.assetThisMonth, { amount: money(Number(data.fixed_assets.depreciation_this_month)) }) : '',
				badge: '',
				icon: 'building-store',
				accent: 'plain' as const,
				href: '/aset'
			}
		];
		return cards;
	});

	// Tanda selalu di depan angka supaya uang masuk dan utang terbaca tanpa berpikir.
	const signed = (value: number): string => (value === 0 ? money(0) : `${value < 0 ? '−' : '+'} ${money(Math.abs(value))}`);

	function change(now: number, before: number): string {
		if (before === 0) return text.noComparison;
		const delta = Math.round(((now - before) / Math.abs(before)) * 100);
		if (delta === 0) return text.unchanged;
		return format(delta > 0 ? text.rose : text.fell, { percent: `${Math.abs(delta)}%` });
	}

	// Baris biaya dibalik tandanya supaya terbaca sebagai pengurang.
	const statement = $derived(profitAndLossLines(data.statement).map((line) => (/^(cost|operating:|operating$|other-expenses)/.test(line.key) && line.amount !== undefined ? { ...line, amount: String(-Number(line.amount)) } : line)));

	// Jembatan laba: dari pendapatan, dikurangi tiap kelompok biaya, sampai laba bersih.
	const bridge = $derived.by(() => {
		const report = data.statement;
		const other = Number(report.other_income.total) - Number(report.other_expenses.total);
		return [
			{ label: text.revenueStep, value: Number(report.revenue.total), total: true },
			{ label: text.costOfSalesStep, value: -Number(report.cost_of_sales.total) },
			{ label: text.grossProfit, value: Number(report.gross_profit), total: true },
			{ label: text.operatingStep, value: -Number(report.operating_expenses.total) },
			...(other !== 0 ? [{ label: text.otherStep, value: other }] : []),
			{ label: text.netProfitStep, value: Number(report.net_profit), total: true }
		];
	});
	const bridgeEmpty = $derived(bridge.every((step) => step.value === 0));
	// Bulan berjalan belum utuh, jadi tren kartu hanya memuat bulan yang sudah selesai.
	const netTrend = $derived(data.months.slice(0, -1).map((row) => Number(row.net_profit)));
	const cashTrend = $derived(cash.daily_estimate === null ? [] : [Number(summary.cash), ...cash.weeks.map((week) => Number(week.closing_cash))]);

	const DUE_ROWS = 5;
	const dueNote = (overdue: number, due: string | null): string => (overdue > 0 ? format(text.dueOverdueNote, { amount: money(overdue) }) : due ? format(text.dueDateNote, { date: formatDate(due) }) : text.dueNoDate);
	// Tagihan pemasok dan pinjaman yang belum lunas, yang jatuh temponya paling dekat lebih dulu.
	const dues = $derived(
		[
			...owed.suppliers.map((row) => ({ label: row.name ?? text.supplierNone, amount: Number(row.remaining), overdue: Number(row.overdue), due: row.nearest_due })),
			...owed.loans.map((row) => ({ label: row.lender, amount: Number(row.remaining), overdue: row.overdue ? Number(row.remaining) : 0, due: row.due_on }))
		]
			.sort((first, second) => (first.due ?? '9999').localeCompare(second.due ?? '9999'))
			.slice(0, DUE_ROWS)
			.map((row) => ({ label: row.label, value: signed(-row.amount), note: dueNote(row.overdue, row.due), emphasis: row.overdue > 0 ? ('bad' as const) : undefined }))
	);

	const leaks = $derived(data.leaks.map((row) => ({ label: row.name, value: signed(-Number(row.this_month)), note: format(text.leakBefore, { amount: money(Number(row.last_month)) }) })));

	const nameOf = (row: Holding): string => row.name ?? text.otherShare;
	const slices = $derived(data.composition.map((row) => ({ label: nameOf(row), value: Number(row.amount) })));
	const cashTotal = $derived(data.cash_accounts.reduce((sum, row) => sum + Math.max(0, Number(row.amount)), 0));

	type HoldingFigure = { label: string; value: string; emphasis?: 'good' | 'bad' };

	/** sign membalik angka utang supaya tampil sebagai pengurang. */
	function holdingFigures(rows: Holding[], total: string, sign: 1 | -1): HoldingFigure[] {
		if (rows.length === 0) return [];
		const emphasis = sign < 0 ? 'bad' : 'good';
		return [...rows.map((row) => ({ label: nameOf(row), value: signed(sign * Number(row.amount)) })), { label: text.holdingTotal, value: signed(sign * Number(total)), emphasis }];
	}
</script>

<div class="flex flex-wrap gap-4">
	{#each figures as figure (figure.key)}
		<a href={figure.href} class="block grow basis-64 rounded-lg laptop:basis-[30%]">
			<SummaryCard label={figure.label} caption={figure.caption} value={figure.value} icon={figure.icon} accent={figure.accent} class="h-full hover:border-brand">
				{#snippet aside()}
					{#if figure.badge}<SummaryBadge accent="plain" label={figure.badge}>{figure.badge}</SummaryBadge>{/if}
				{/snippet}
				{#snippet extra()}
					{#if figure.note}<span class="text-xs text-brand-muted">{figure.note}</span>{/if}
					{#if figure.key === 'cash' && cashTrend.length > 1}
						<Sparkline values={cashTrend} class="h-8 text-brand" />
						<span class="text-xs text-brand-muted">{format(text.cashTrendCaption, { count: cash.weeks.length })}</span>
					{:else if figure.key === 'net' && netTrend.length > 1}
						<Sparkline values={netTrend} class="h-8 text-brand" />
						<span class="text-xs text-brand-muted">{format(text.netTrendCaption, { count: netTrend.length })}</span>
					{/if}
				{/snippet}
			</SummaryCard>
		</a>
	{/each}
</div>
<div class="grid grid-cols-1 gap-6 laptop:grid-cols-2">
	<Card>
		<CardHeader title={text.cashByAccount} description={text.cashByAccountHint} />
		{#if data.cash_accounts.length === 0}
			<p class="mt-4 text-base text-brand-muted">{text.noShare}</p>
		{:else}
			<ul class="mt-4 flex flex-col gap-4">
				{#each data.cash_accounts as row (nameOf(row))}
					<li>
						<div class="mb-1 flex flex-wrap justify-between gap-2 text-base">
							<span>{nameOf(row)}</span>
							<span class="tabular-nums">{formatRupiah(row.amount)}</span>
						</div>
						<ShareBar value={cashTotal > 0 ? (Number(row.amount) / cashTotal) * 100 : 0} />
					</li>
				{/each}
			</ul>
		{/if}
	</Card>
	<Card>
		<CardHeader title={text.debtDetail} description={text.owedHint} />
		<div class="mt-4"><FigureList figures={holdingFigures(data.liabilities, data.total_liabilities, -1)} empty={text.debtNone} /></div>
		{#if dues.length > 0}
			<div class="mt-6"><FigureList title={text.dueTitle} figures={dues} /></div>
		{/if}
		<p class="mt-3 text-sm"><a class="font-semibold text-brand hover:underline" href="/hutang-piutang">{text.openDebts}</a></p>
	</Card>
</div>
<Card>
	<CardHeader title={text.statementTitle} description={text.statementHint} />
	{#if !bridgeEmpty}<WaterfallChart steps={bridge} label={text.bridgeTitle} period={text.bridgeHint} valueText={signed} />{/if}
	<Statement lines={statement} caption={text.statementTitle} />
</Card>
<Card>
	<CardHeader title={text.monthlyTrend} />
	<SeriesChart
		label={text.monthlyTrend}
		period={trendHint}
		labels={trend.map((row) => row.label)}
		series={[
			{ name: text.profitActual, values: trend.map((row) => row.actual), color: colors.income },
			...(profit.months.length > 0 ? [{ name: text.profitEstimate, values: trend.map((row) => row.estimate), color: colors.profit, kind: 'line' as const }] : [])
		]}
		tooltipFormat={money}
		class="h-72 laptop:h-80"
	/>
</Card>
<Card>
	<CardHeader title={text.dailyTrend} />
	<SeriesChart
		label={text.dailyTrend}
		period={text.dailyTrendHint}
		labels={data.days.map((row) => formatDayMonth(row.day))}
		series={[
			{ name: text.grossProfit, values: data.days.map((row) => Number(row.gross_profit)), color: colors.income },
			{ name: text.profitSeries, values: data.days.map((row) => Number(row.net_profit)), color: colors.profit, kind: 'line' }
		]}
		tooltipFormat={money}
		class="h-72 laptop:h-80"
	/>
</Card>
<Card>
	<CardHeader title={text.cashInOut} />
	<SeriesChart
		label={text.cashInOut}
		period={format(text.cashInOutHint, { count: data.cash_months.length, inflow: money(cashIn), outflow: money(cashOut), net: signed(cashIn - cashOut) })}
		labels={data.cash_months.map((row) => formatMonthYear(row.month))}
		series={[
			{ name: text.cashInSeries, values: data.cash_months.map((row) => Number(row.inflow)), color: colors.income },
			{ name: text.cashOutSeries, values: data.cash_months.map((row) => Number(row.outflow)), color: colors.expense }
		]}
		tooltipFormat={money}
		class="h-64"
	/>
</Card>
<Card>
	<CardHeader title={text.cashForecast} />
	<SeriesChart
		label={text.cashForecast}
		period={cash.daily_estimate === null ? format(text.cashForecastWaiting, { count: cash.days_needed }) : dueWeeks ? text.cashForecastHint : text.cashForecastNoDue}
		labels={cash.weeks.map((week) => formatDayMonth(week.start))}
		series={[
			...(dueWeeks ? [{ name: text.dueSeries, values: cash.weeks.map((week) => Number(week.known_obligations)), color: colors.expense }] : []),
			{ name: text.cashSeries, values: cash.weeks.map((week) => Number(week.closing_cash)), color: colors.profit, kind: 'line' as const }
		]}
		tooltipFormat={money}
		class="h-64"
	/>
</Card>
<div class="grid grid-cols-1 gap-6 laptop:grid-cols-2">
	<Card>
		<CardHeader title={text.costComposition} />
		{#if slices.length === 0}
			<p class="mt-4 text-base text-brand-muted">{text.noShare}</p>
		{:else}
			<DonutChart {slices} valueText={money} label={text.costComposition} period={text.costCompositionHint} />
		{/if}
	</Card>
	<Card>
		<CardHeader title={text.marginTrend} />
		<SeriesChart
			label={text.marginTrend}
			period={text.marginTrendHint}
			labels={data.months.map((row) => formatMonthYear(row.month))}
			series={[{ name: text.netMargin, values: data.months.map((row) => Math.round(share(Number(row.net_profit), row))), color: colors.profit, kind: 'line' }]}
			format={percent}
		/>
	</Card>
	<Card>
		<CardHeader title={text.leakDetail} description={text.leakDetailHint} />
		<div class="mt-4"><FigureList figures={leaks} empty={text.leakNone} /></div>
	</Card>
	<Card>
		<CardHeader title={text.ownedTitle} description={text.ownedHint} />
		<div class="mt-4"><FigureList figures={holdingFigures(data.assets, data.total_assets, 1)} empty={text.ownedNone} /></div>
	</Card>
</div>
{#if data.costs.length > 0}
	<Card>
		<CardHeader title={text.costChange} />
		<SeriesChart
			label={text.costChange}
			period={text.costChangeHint}
			labels={data.costs.map((row) => row.name)}
			series={[
				{ name: text.lastMonth, values: data.costs.map((row) => Number(row.last_month)), color: chartInk().axis },
				{ name: text.thisMonth, values: data.costs.map((row) => Number(row.this_month)), color: colors.expense }
			]}
			tooltipFormat={money}
			class="h-72"
		/>
	</Card>
{/if}
