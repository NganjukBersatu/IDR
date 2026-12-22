<script lang="ts">
	import { goto } from '$app/navigation';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { listTitles } from '$mgmt/text';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import Tabs from '$lib/components/tabs/Tabs.svelte';
	import { account } from '$mgmt/account.svelte';
	import { componentsApi, type PayrollComponent } from '$mgmt/payroll/api';
	import { amountTypeText, componentKindText, componentText as text, deductionAccountText } from '$mgmt/text';

	let tab = $state('active');
	let rows = $state<PayrollComponent[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;


	const canManage = $derived(account.permissions.has('payroll.manage'));
	const columns: Column<PayrollComponent>[] = [
		{ key: 'name', label: text.name, value: (row) => row.name, align: 'left' },
		{ key: 'kind', label: text.kind, value: (row) => componentKindText[row.kind] ?? row.kind, align: 'left' },
		{ key: 'type', label: text.amountType, value: (row) => amountTypeText[row.amount_type] ?? row.amount_type, align: 'left' },
		{ key: 'deductionAccount', label: text.deductionAccount, value: (row) => (row.kind === 'deduction' && row.deduction_account ? (deductionAccountText[row.deduction_account] ?? row.deduction_account) : ''), align: 'left' }
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await componentsApi.list(tab === 'archived', more ? nextToken : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.components] : page.components;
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
		{#if canManage}<Button label={text.add} icon="plus" variant="primary" href="/penggajian/komponen/baru" />{/if}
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
	{:else if !loading && rows.length === 0}
		<Card><p class="text-base font-semibold">{tab === 'archived' ? text.noArchived : text.noComponents}</p></Card>
	{:else}
		<ListCard title={listTitles.components}>
			<DataTable unit="komponen" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/penggajian/komponen/${row.id}`)} />
		</ListCard>
	{/if}
</div>

