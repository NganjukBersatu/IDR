<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import FixButton from '$mgmt/detail-list/FixButton.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { ledgerApi, type Entry, type EntryLine } from '$mgmt/ledger/api';
	import { ledgerText as text, sourceText } from '$mgmt/text';

	const LIST = '/pembukuan/jurnal';

	let entry = $state<Entry | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let reversing = $state(false);
	let busy = $state(false);
	let reverseError = $state('');
	let request = 0;

	const id = $derived(page.params.id ?? '');
	const canRecord = $derived(account.permissions.has('ledger.record'));
	const reversible = $derived(entry !== null && canRecord && entry.source_type === 'manual' && !entry.reversed && !entry.reverses_entry_id);
	const fix = $derived(
		entry && {
			path: '/pembukuan/catat-jurnal',
			id: entry.id,
			values: {
				entryDate: entry.entry_date,
				memo: entry.memo,
				outletId: entry.outlet_id ?? '',
				lines: JSON.stringify(entry.lines.map((line) => [line.account_id, rupiahInput(line.debit), rupiahInput(line.credit)]))
			}
		}
	);
	const total = $derived(entry ? entry.lines.reduce((sum, line) => sum + Number(line.debit), 0) : 0);
	const details = $derived.by((): Detail[] => {
		if (!entry) return [];
		const rows: Detail[] = [
			{ label: text.date, value: formatDate(entry.entry_date) },
			{ label: text.description, value: entry.memo },
			{ label: text.source, value: sourceText[entry.source_type] ?? entry.source_type }
		];
		const outlet = account.me?.outlets.find((candidate) => candidate.id === entry?.outlet_id)?.name;
		if (outlet) rows.push({ label: text.branch, value: outlet });
		if (entry.original_date) rows.push({ label: text.originalDate, value: format(text.movedFrom, { date: formatDate(entry.original_date) }) });
		rows.push({ label: text.total, value: formatRupiah(total), strong: true });
		return rows;
	});
	const columns: Column<EntryLine & { key: string }>[] = [
		{ key: 'account', label: text.account, value: (line) => `${line.account_code} · ${line.account_name}`, align: 'left' },
		{ key: 'debit', label: text.debit, value: (line) => (Number(line.debit) ? formatRupiah(line.debit) : ''), align: 'right' },
		{ key: 'credit', label: text.credit, value: (line) => (Number(line.credit) ? formatRupiah(line.credit) : ''), align: 'right' }
	];
	const lines = $derived((entry?.lines ?? []).map((line, index) => ({ ...line, key: String(index) })));

	async function load(): Promise<void> {
		const mine = ++request;
		loading = true;
		problem = '';
		try {
			const found = await ledgerApi.journal(id);
			if (mine === request) entry = found;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	async function confirmReverse(): Promise<void> {
		if (!entry) return;
		busy = true;
		reverseError = '';
		try {
			await ledgerApi.reverse(entry.id, '');
			reversing = false;
			toast.show(text.reverseDone, 'ok');
			await load();
		} catch (error) {
			reverseError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<PageHeader title={text.journalDetail}>
	{#snippet leading()}
		<Button label={text.backToJournals} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto(LIST)} />
	{/snippet}
	{#snippet actions()}
		{#if reversible && fix}<FixButton {...fix} />{/if}
		{#if reversible}
			<Button
				label={text.reverse}
				icon="arrow-back-up"
				onclick={() => {
					reversing = true;
					reverseError = '';
				}}
			/>
		{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading || !entry}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<CardHeader title={text.journalSummary} />
			{#if entry.reverses_entry_id || entry.reversed || entry.source_type !== 'manual'}
				<div class="mt-3 flex flex-wrap items-center gap-2">
					{#if entry.reverses_entry_id}<Badge>{text.reversal}</Badge>{/if}
					{#if entry.reversed}<Badge tone="warning">{text.reversed}</Badge>{/if}
					{#if entry.source_type !== 'manual'}<Badge>{text.automatic}</Badge>{/if}
				</div>
			{/if}
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		<ListCard title={text.journalLines}>
			<DataTable {columns} rows={lines} rowKey={(line) => line.key} />
		</ListCard>
	{/if}
</div>

<ConfirmDialog open={reversing} title={text.reverseTitle} confirmLabel={text.reverseConfirm} danger {busy} error={reverseError} onconfirm={() => void confirmReverse()} oncancel={() => (reversing = false)}>
	<p>{text.reverseBody}</p>
</ConfirmDialog>
