<script lang="ts">
	import { goto } from '$app/navigation';
	import MoreButton from '$lib/components/button/MoreButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import { sessionDayPath } from '$lib/nav/pages';
	import { sessionDayColumns } from '../columns';
	import type { SessionDaysState } from '../session-days.svelte';
	import { pageText } from '$lib/text/pages';
	import { sessionDaysText } from '$lib/text/session-days';

	let { days }: { days: SessionDaysState } = $props();
</script>

<Card flush>
	<CardHeader divided title={sessionDaysText.listTitle} description={sessionDaysText.listDescription}>
		{#snippet actions()}
			<MoreButton exporter={{ title: pageText.exportTitles.sessionDays, columns: sessionDayColumns, rows: () => days.exportRows() }} />
		{/snippet}
	</CardHeader>
	{#if days.error}
		<Notice text={days.error} />
	{:else if days.data === null}
		<Notice loading text={sessionDaysText.loading} />
	{:else if days.data.total === 0}
		<Notice text={sessionDaysText.none} />
	{:else}
		<DataTable columns={sessionDayColumns} rows={days.data.items} rowKey={(item) => item.day} trailing="pendapatan" loading={days.loading} onopen={(item) => void goto(sessionDayPath(item.day))} />
		<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
			<Pager page={days.data.page} total={days.data.total} unit={sessionDaysText.unit} list="riwayat-harian" disabled={days.loading} onchange={(page) => days.setPage(page)} />
		</div>
	{/if}
</Card>
