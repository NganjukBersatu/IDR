<script lang="ts">
	import { goto } from '$app/navigation';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import Tabs from '$lib/components/tabs/Tabs.svelte';
	import { account } from '$mgmt/account.svelte';
	import { suppliersApi, type Supplier } from '$mgmt/payables/api';
	import { supplierText as text } from '$mgmt/text';

	let tab = $state('active');
	let rows = $state<Supplier[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;
	let search = $state('');



	const outlets = $derived(account.me?.outlets ?? []);
	const branchName = (outletId: string | null): string => (outletId ? (outlets.find((outlet) => outlet.id === outletId)?.name ?? '') : text.allBranches);
	const columns: Column<Supplier>[] = [
		{ key: 'name', label: text.name, value: (row) => row.name, align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => branchName(row.outlet_id), align: 'left' },
		{ key: 'phone', label: text.phone, value: (row) => row.phone ?? '', align: 'left' },
		{ key: 'note', label: text.note, value: (row) => row.note ?? '', align: 'left' }
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await suppliersApi.list(tab === 'archived', more ? nextToken : null, undefined, search);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.suppliers] : page.suppliers;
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
		void tab;
		void search;
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<Button label={text.newSupplier} icon="plus" variant="primary" href="/pemasok/baru" />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<Tabs
		label={text.title}
		bind:value={tab}
		tabs={[
			{ key: 'active', label: text.active },
			{ key: 'archived', label: text.archived }
		]}
	/>
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		<ListCard title={text.listTitle} {search} searchPlaceholder={text.searchPlaceholder} onsearch={(query) => (search = query)}>
			{#if !loading && rows.length === 0}
				<div class="p-4 tablet:p-5">
					{#if search}
						<p class="text-sm text-brand-muted">{text.noMatch}</p>
					{:else}
						{#if tab === 'archived'}
							<p class="text-base font-semibold">{text.noArchived}</p>
						{:else}
							<p class="text-base font-semibold">{text.noSuppliers}</p>
							<p class="mt-1 text-sm text-brand-muted">{text.noSuppliersHint}</p>
						{/if}
					{/if}
				</div>
			{:else}
				<DataTable unit="pemasok" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/pemasok/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>

