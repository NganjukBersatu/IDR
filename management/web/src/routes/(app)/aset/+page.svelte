<script lang="ts">
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { listTitles } from '$mgmt/text';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters, voidedFilter } from '$mgmt/ledger/page-filters.svelte';
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { fixedAssetsApi, type FixedAsset } from '$mgmt/fixed-assets/api';
	import { assetStatus } from '$mgmt/fixed-assets/asset-status';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { assetCategoryText, assetText as text } from '$mgmt/text';

	let rows = $state<FixedAsset[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;


	const canRecord = $derived(account.permissions.has('ledger.record'));
	const columns: Column<FixedAsset>[] = [
		{ key: 'name', label: text.name, value: (row) => row.name, align: 'left' },
		{ key: 'category', label: text.category, value: (row) => assetCategoryText[row.category] ?? row.category, align: 'left' },
		{ key: 'since', label: text.inService, value: (row) => formatDate(row.in_service_on), align: 'left' },
		{ key: 'status', label: text.status, value: assetStatus, align: 'left' },
		{ key: 'cost', label: text.cost, value: (row) => formatRupiah(row.cost), align: 'right' },
		{ key: 'book', label: text.bookValue, value: (row) => (row.voided || row.disposed_on ? '-' : formatRupiah(row.book_value)), align: 'right', class: () => 'font-semibold' }
	];

	const voided = voidedFilter('assets');
	const filters = pageFilters({ month: false, extra: [voided.filter] });

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await fixedAssetsApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null, voided.included);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.assets] : page.assets;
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
		void ledgerFilter.range.outlet_id;
		void voided.included;
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canRecord}<Button label={text.add} icon="plus" variant="primary" href="/aset/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noAssets}</p>
			{#if canRecord}<p class="mt-1 text-sm text-brand-muted">{text.noAssetsHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.assets}>
			<DataTable unit="aset" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/aset/${row.id}`)} />
		</ListCard>
	{/if}
</div>

