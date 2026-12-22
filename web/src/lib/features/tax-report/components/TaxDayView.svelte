<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import Button from '$lib/components/button/Button.svelte';
	import MoreButton from '$lib/components/button/MoreButton.svelte';
	import Banner from '$lib/components/card/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import SummaryCard from '$lib/components/card/SummaryCard.svelte';
	import PageIntro from '$lib/components/header/PageIntro.svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import { formatRupiah } from '$lib/format/currency';
	import { formatWeekdayDay } from '$lib/format/datetime';
	import { actionText } from '$lib/text/actions';
	import { format } from '$lib/text/format';
	import { listText } from '$lib/text/lists';
	import { taxReportText as text } from '$lib/text/tax-report';
	import { live } from '$lib/live/live';
	import { SALES_TABLES } from '$lib/live/tables';
	import { orderPath, PAGES } from '$lib/nav/pages';
	import { taxOrderColumns } from '../columns';
	import type { TaxDayState } from '../tax-day.svelte';

	let { day }: { day: TaxDayState } = $props();

	const title = $derived(day.valid ? format(text.dayTitle, { day: formatWeekdayDay(day.day) }) : text.invalidDay);

	onMount(() => {
		if (!day.valid) return;
		void day.load();
		return live.on(SALES_TABLES, () => void day.load());
	});
</script>

<div class="flex flex-col gap-4 tablet:gap-6">
	<PageIntro {title} description={text.dayDescription} items={[{ label: PAGES.taxReport.label, href: PAGES.taxReport.path }, { label: title }]} />

	{#if day.valid}
		{#if day.error}
			<Banner tone="danger" icon="alert-triangle" title={listText.reportLoadFailedTitle}>
				{day.error}
				{#snippet action()}
					<Button label={actionText.retry} onclick={() => void day.load()} />
				{/snippet}
			</Banner>
		{/if}
		{#if day.totals}
			<div class="grid grid-cols-1 gap-4 tablet:grid-cols-3">
				<SummaryCard label={text.totalTax} caption={formatWeekdayDay(day.day)} value={formatRupiah(day.totals.tax_income)} icon="receipt-tax" accent="primary" />
				<SummaryCard label={text.sales} caption={text.withoutTax} value={formatRupiah(day.totals.sales_income)} icon="shopping-bag" accent="accent" />
				<SummaryCard label={text.paidByCustomers} caption={text.salesPlusTax} value={formatRupiah(day.totals.income_total)} icon="wallet" accent="ink" />
			</div>
		{/if}
		<Card flush>
			<CardHeader divided title={text.transactionsTitle} description={text.transactionsDescription}>
				{#snippet actions()}
					<MoreButton exporter={{ title, columns: taxOrderColumns, rows: () => day.exportRows() }} />
				{/snippet}
			</CardHeader>
			{#if day.orders === null}
				{#if !day.error}<Notice loading text={text.transactionsLoading} />{/if}
			{:else if day.orders.count === 0}
				<Notice text={text.noTransactions} />
			{:else}
				<DataTable
					sort={day.sort}
					columns={taxOrderColumns}
					rows={day.orders.rows}
					rowKey={(row) => row.id}
					trailing="pajak"
					onopen={(row) => {
						if (row.session_id) void goto(orderPath(row.session_id, row.id));
					}}
				/>
				<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
					<Pager page={day.orders.page} total={day.orders.count} unit="transaksi" onchange={(page) => day.setPage(page)} />
				</div>
			{/if}
		</Card>
	{/if}
</div>
