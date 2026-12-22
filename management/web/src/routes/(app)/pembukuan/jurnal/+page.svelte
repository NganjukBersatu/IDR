<script lang="ts">
	import ExportButton from '$mgmt/reports/ExportButton.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import { goto } from '$app/navigation';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type Entry } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { ledgerText as text, sourceText } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let rows = $state<Entry[]>([]);
	let nextToken = $state<string | null>(null);
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;
	let search = $state('');
	const filters = pageFilters();

	const canRecord = $derived(account.permissions.has('ledger.record'));

	const total = (entry: Entry): number => entry.lines.reduce((sum, line) => sum + Number(line.debit), 0);
	const columns: Column<Entry>[] = [
		{ key: 'date', label: text.date, value: (row) => formatDate(row.entry_date), align: 'left' },
		{ key: 'memo', label: text.description, value: (row) => row.memo, align: 'left' },
		{ key: 'source', label: text.source, value: (row) => sourceText[row.source_type] ?? row.source_type, align: 'left' },
		{ key: 'total', label: text.total, value: (row) => formatRupiah(total(row)), align: 'right' }
	];

	async function load(more = false, quiet = false): Promise<void> {
		const mine = more ? request : ++request;
		if (more) loadingMore = true;
		else if (!quiet) {
			loading = true;
			rows = [];
		}
		problem = '';
		try {
			const page = await ledgerApi.journals(ledgerFilter.range, search, more ? nextToken : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.rows] : page.rows;
			nextToken = page.next_page_token;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) {
				loading = false;
				loadingMore = false;
			}
		}
	}

	$effect(() => {
		void ledgerFilter.range;
		void search;
		void load();
	});

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(false, true)));
</script>

<PageHeader title={text.journals} description={text.journalsDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading} />
		<ExportButton file={(fileFormat) => ledgerApi.exportJournals(ledgerFilter.range, search, fileFormat)} disabled={loading || problem !== ''} />
		{#if canRecord}<Button label={text.record} icon="plus" variant="primary" href="/pembukuan/catat-jurnal" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		<ListCard title={text.journalListTitle} {search} searchPlaceholder={text.journalSearch} onsearch={(query) => (search = query)}>
			{#if !loading && rows.length === 0}
				<div class="p-4 tablet:p-5">
					{#if search}
						<p class="text-sm text-brand-muted">{text.journalNoMatch}</p>
					{:else}
						<p class="text-base font-semibold">{text.noEntries}</p>
						<p class="mt-1 text-sm text-brand-muted">{text.noEntriesHint}</p>
					{/if}
				</div>
			{:else}
				<DataTable unit="jurnal" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/pembukuan/jurnal/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>
