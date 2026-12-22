<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resumeFlag, safeReturnPath } from '$mgmt/form/form-draft';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import Tabs from '$lib/components/tabs/Tabs.svelte';
	import { expenseCategoriesApi, type ExpenseCategory } from '$mgmt/payables/api';
	import { expenseCategoryText as text } from '$mgmt/text';

	const back = $derived(safeReturnPath(page.url.searchParams.get('kembali')));
	let tab = $state('active');
	let rows = $state<ExpenseCategory[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;



	const columns: Column<ExpenseCategory>[] = [
		{ key: 'name', label: text.name, value: (row) => row.name, align: 'left' }
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await expenseCategoriesApi.list(more ? nextToken : null, undefined, tab === 'archived');
			if (mine !== request) return;
			rows = more ? [...rows, ...page.categories] : page.categories;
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
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		{#if back}<Button label={text.returnToForm} icon="arrow-left" variant="secondary" href={`${back}?${resumeFlag}=1`} />{/if}
		<Button label={text.newCategory} icon="plus" variant="primary" href={back ? `/kategori-pengeluaran/baru?kembali=${back}` : '/kategori-pengeluaran/baru'} />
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
		<ListCard title={text.listTitle}>
			{#if !loading && rows.length === 0}
				<div class="p-4 tablet:p-5">
					{#if tab === 'archived'}
						<p class="text-base font-semibold">{text.noArchived}</p>
					{:else}
						<p class="text-base font-semibold">{text.noCategories}</p>
						<p class="mt-1 text-sm text-brand-muted">{text.noCategoriesHint}</p>
					{/if}
				</div>
			{:else}
				<DataTable unit="kategori" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/kategori-pengeluaran/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>

