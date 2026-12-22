<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import MoreButton from '$lib/components/button/MoreButton.svelte';
	import Badge from '$lib/components/card/Badge.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import FigureList from '$lib/components/card/FigureList.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import PageIntro from '$lib/components/header/PageIntro.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import { EMPTY_VALUE } from '$lib/format/currency';
	import { formatWeekdayDay } from '$lib/format/datetime';
	import { live } from '$lib/live/live';
	import { SALES_TABLES } from '$lib/live/tables';
	import { PAGES, SESSION_DAYS_TAB, sessionPath } from '$lib/nav/pages';
	import { sessionOfDayColumns } from '../columns';
	import { dayFigures } from '../figures';
	import SoldItemsPanel from '../../sold-items/components/SoldItemsPanel.svelte';
	import type { SessionDayState } from '../session-day.svelte';
	import { pageText } from '$lib/text/pages';
	import { sessionDaysText } from '$lib/text/session-days';
	import { soldItemsText } from '$lib/text/sold-items';
	import { termText } from '$lib/text/terms';
	import { format } from '$lib/text/format';

	let { day }: { day: SessionDayState } = $props();

	const title = $derived(day.valid ? format(sessionDaysText.dayTitle, { day: formatWeekdayDay(day.day) }) : sessionDaysText.invalidDay);

	onMount(() => {
		if (!day.valid) return;
		void day.load();
		return live.on(SALES_TABLES, () => void day.refresh());
	});
</script>

<div class="flex flex-col gap-4 tablet:gap-6">
	<PageIntro
		{title}
		description={sessionDaysText.dayDescription}
		items={[{ label: PAGES.sessionHistory.label, href: `${PAGES.sessionHistory.path}?tab=${SESSION_DAYS_TAB}` }, { label: title }]}
	/>

	{#if day.valid}
		{#if day.summary}
			<Card>
				<FigureList title={sessionDaysText.figuresTitle} figures={dayFigures(day.summary)} />
			</Card>
		{/if}
		<Card flush>
			<CardHeader divided title={sessionDaysText.soldTitle} description={sessionDaysText.soldDescription} />
			<SoldItemsPanel sold={day.sold} empty={soldItemsText.noneInPeriod} list="hari-menu-terjual" title={`${pageText.exportTitles.soldItems} ${formatWeekdayDay(day.day)}`} />
		</Card>

		<Card flush>
			<CardHeader divided title={sessionDaysText.sessionsTitle} description={sessionDaysText.sessionsDescription}>
				{#snippet actions()}
					<MoreButton exporter={{ title: `${pageText.exportTitles.sessionsOfDay} ${formatWeekdayDay(day.day)}`, columns: sessionOfDayColumns, rows: async () => day.sessions ?? [] }} />
				{/snippet}
			</CardHeader>
			{#if day.error}
				<Notice text={day.error} />
			{:else if day.sessions === null}
				<Notice loading text={sessionDaysText.loading} />
			{:else if day.sessions.length === 0}
				<Notice text={sessionDaysText.noSessions} />
			{:else}
				<DataTable columns={sessionOfDayColumns} rows={day.sessions} rowKey={(row) => row.id} trailing="selisih" onopen={(row) => void goto(sessionPath(row.id))}>
					{#snippet first(row)}
						<span class="inline-flex items-center gap-2">
							<span>{row.cashier_username}</span>
							{#if row.running}<Badge tone="success">{termText.running}</Badge>{/if}
						</span>
						<span class="block text-xs font-normal text-brand-muted">{row.shift_code ?? EMPTY_VALUE}</span>
					{/snippet}
				</DataTable>
			{/if}
		</Card>
	{:else}
		<Notice text={sessionDaysText.invalidDay} />
	{/if}
</div>
