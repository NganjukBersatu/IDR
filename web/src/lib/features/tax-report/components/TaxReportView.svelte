<script lang="ts">
	import { goto } from '$app/navigation';
	import type { DailyOverview } from '$lib/api/types';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import { formatRupiah } from '$lib/format/currency';
	import { taxDayPath } from '$lib/nav/pages';
	import { taxColumns, taxLines } from '../columns';
	import type { TaxReportState } from '../tax-report.svelte';
	import { taxReportText as text } from '$lib/text/tax-report';

	let { data, report }: { data: DailyOverview; report: TaxReportState } = $props();

	const lines = $derived(taxLines(report));
	const shown = $derived(report.pageOf(lines));
</script>

<div class="flex flex-col gap-4 tablet:gap-6">
	<div class="grid grid-cols-1 gap-4 tablet:grid-cols-3">
		<SummaryCard label={text.totalTax} caption={report.periodLabel} value={formatRupiah(data.total.tax_income)} icon="receipt-tax" accent="primary" />
		<SummaryCard label={text.sales} caption={text.withoutTax} value={formatRupiah(data.total.sales_income)} icon="shopping-bag" accent="accent" />
		<SummaryCard label={text.paidByCustomers} caption={text.salesPlusTax} value={formatRupiah(data.total.income_total)} icon="wallet" accent="ink" />
	</div>

	<Card flush>
		<CardHeader divided title={text.perDayTitle} description={text.perDayDescription} />
		{#if lines.length === 0}
			<Notice text={text.noSales} />
		{:else}
			<DataTable columns={taxColumns} rows={shown.rows} rowKey={(line) => line.date} trailing="pajak" onopen={(line) => void goto(taxDayPath(line.date))} />
			<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
				<Pager page={shown.page} total={lines.length} unit="hari" list="laporan-pajak" onchange={(page) => report.setPage(page)} />
			</div>
		{/if}
	</Card>
</div>
