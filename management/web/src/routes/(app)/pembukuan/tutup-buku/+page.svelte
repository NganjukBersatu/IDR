<script lang="ts">
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { ledgerApi } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { ledgerText as text, listColumns, listTitles } from '$mgmt/text';

	let closed = $state<Set<string>>(new Set());
	let loading = $state(true);
	let problem = $state('');

	const columns = [
		{ key: 'month', label: listColumns.month, value: (month: { label: string }) => month.label },
		{ key: 'status', label: listColumns.status, align: 'left' as const, value: (month: { value: string }) => (closed.has(month.value) ? text.closed : text.open) }
	];

	async function load(): Promise<void> {
		loading = true;
		problem = '';
		try {
			const periods = await ledgerApi.periods();
			closed = new Set(periods.filter((period) => period.closed).map((period) => period.month_start.slice(0, 7)));
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		} finally {
			loading = false;
		}
	}


	$effect(() => {
		void load();
	});
</script>

<PageHeader title={text.periods} description={text.periodsDescription} />

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		<ListCard title={listTitles.periods}>
			<DataTable unit="bulan" {columns} rows={ledgerFilter.months} rowKey={(month) => month.value} {loading} onopen={(month) => void goto(`/pembukuan/tutup-buku/${month.value}`)}>
				{#snippet cell(month, column)}
					{#if column.key === 'status'}
						<Badge tone={closed.has(month.value) ? 'neutral' : 'success'}>{column.value(month)}</Badge>
					{:else}
						{column.value(month)}
					{/if}
				{/snippet}
			</DataTable>
		</ListCard>
	{/if}
</div>

