<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatMonthYear } from '$lib/date/range';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { ledgerApi } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { ledgerText as text, listColumns } from '$mgmt/text';

	let closed = $state<boolean | null>(null);
	let problem = $state('');
	let asking = $state(false);
	let busy = $state(false);
	let askError = $state('');

	const month = $derived(page.params.month ?? '');
	const known = $derived(ledgerFilter.months.some((item) => item.value === month));
	const label = $derived(known ? formatMonthYear(`${month}-01`) : '');
	const canClose = $derived(account.permissions.has('ledger.close'));
	const details = $derived<Detail[]>([
		{ label: text.periodMonth, value: label },
		{ label: listColumns.status, value: closed ? text.closed : text.open }
	]);

	async function load(): Promise<void> {
		problem = '';
		if (!known) {
			problem = text.periodMissing;
			return;
		}
		try {
			const periods = await ledgerApi.periods();
			closed = periods.some((period) => period.closed && period.month_start.slice(0, 7) === month);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function confirm(): Promise<void> {
		busy = true;
		askError = '';
		try {
			const saved = await ledgerApi.setPeriod(`${month}-01`, !closed);
			closed = saved.closed;
			asking = false;
			toast.show(closed ? text.closedDone : text.reopenedDone, 'ok');
		} catch (error) {
			askError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void month;
		void load();
	});
</script>

<PageHeader title={label || text.periods}>
	{#snippet leading()}
		<Button label={text.periodBackToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/pembukuan/tutup-buku')} />
	{/snippet}
	{#snippet actions()}
		{#if closed !== null}<Badge tone={closed ? 'neutral' : 'success'}>{closed ? text.closed : text.open}</Badge>{/if}
		{#if closed !== null && canClose}<Button label={closed ? text.reopenMonth : text.closeMonth} variant={closed ? 'tertiary' : 'primary'} onclick={() => (asking = true)} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if closed === null}
		<Card><SkeletonList rows={3} /></Card>
	{:else}
		<Card>
			<CardHeader title={text.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
	{/if}
</div>

<ConfirmDialog
	open={asking}
	title={format(closed ? text.reopenTitle : text.closeTitle, { month: label })}
	confirmLabel={closed ? text.reopenMonth : text.closeMonth}
	danger={closed === true}
	{busy}
	error={askError}
	onconfirm={() => void confirm()}
	oncancel={() => (asking = false)}
>
	<p>{closed ? text.reopenBody : text.closeBody}</p>
</ConfirmDialog>
