<script lang="ts">
	import { termText } from '$lib/text/terms';
	import { whenChanged } from '$lib/stores/when-changed.svelte';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import Tabs from '$lib/components/tabs/Tabs.svelte';
	import CancellationsPanel from '$lib/features/cancellations/components/CancellationsPanel.svelte';
	import { CancellationsState } from '$lib/features/cancellations/cancellations.svelte';
	import { CANCELLATIONS_TAB, SESSION_DAYS_TAB } from '$lib/nav/pages';
	import SessionDaysPanel from '$lib/features/session-days/components/SessionDaysPanel.svelte';
	import { SessionDaysState } from '$lib/features/session-days/session-days.svelte';
	import { sessionDaysText } from '$lib/text/session-days';
	import ReportShell from '$lib/features/report/ReportShell.svelte';
	import SessionHistoryView from '$lib/features/session-history/components/SessionHistoryView.svelte';
	import { sessionDaySeed } from '$lib/features/session-history/day-seed';
	import { SessionHistoryState } from '$lib/features/session-history/session-history.svelte';
	import { live } from '$lib/live/live';
	import { enter } from '$lib/motion/transitions';
	import { pageText } from '$lib/text/pages';

	const SESSIONS_TAB = 'sesi';

	const history = new SessionHistoryState(sessionDaySeed(page.url.searchParams));
	const cancellations = new CancellationsState();
	const days = new SessionDaysState(() => history.range);

	const requestedTab = page.url.searchParams.get('tab');
	let tab = $state(requestedTab === CANCELLATIONS_TAB || requestedTab === SESSION_DAYS_TAB ? requestedTab : SESSIONS_TAB);

	const tabs = $derived([
		{ key: SESSIONS_TAB, label: termText.cashierSession },
		{ key: SESSION_DAYS_TAB, label: sessionDaysText.tab },
		...(cancellations.canDecide ? [{ key: CANCELLATIONS_TAB, label: pageText.cancellationRequests, count: cancellations.loaded ? cancellations.total : undefined }] : [])
	]);

	whenChanged(() => history.query.branch, () => void cancellations.queryChanged());
	whenChanged(() => [history.range, history.query.branch], () => void days.restart());
	onMount(() => live.on(cancellations.tables, () => {
		void cancellations.refresh();
		void days.refresh();
	}));
</script>

<ReportShell report={history} title={pageText.sessionHistoryTitle} description={pageText.sessionHistoryDescription}>
	{#snippet children(data)}
		<Tabs {tabs} label={pageText.pageContents} bind:value={tab} class="mb-4" />
		{#key tab}
			<div in:enter>
				{#if tab === CANCELLATIONS_TAB && cancellations.canDecide}
					<CancellationsPanel {cancellations} allBranches={history.query.branch === null} />
				{:else if tab === SESSION_DAYS_TAB}
					<SessionDaysPanel {days} />
				{:else}
					<SessionHistoryView {data} {history} />
				{/if}
			</div>
		{/key}
	{/snippet}
</ReportShell>
