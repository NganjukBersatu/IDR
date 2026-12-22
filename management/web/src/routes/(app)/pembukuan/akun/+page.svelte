<script lang="ts">
	import { goto } from '$app/navigation';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { Filters } from '$lib/components/filter/filters.svelte';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type Account } from '$mgmt/ledger/api';
	import { accountKindText, ledgerText as text } from '$mgmt/text';

	let accounts = $state<Account[]>([]);
	let loading = $state(true);
	let problem = $state('');
	let search = $state('');
	const filters = new Filters(
		[
			{ kind: 'select', key: 'jenis', label: text.accountKindFilter, options: Object.entries(accountKindText).map(([value, label]) => ({ value, label })) },
			{ kind: 'select', key: 'status', label: text.accountStatusFilter, options: [{ value: 'active', label: text.activeOnly }, { value: 'archived', label: text.archivedOnly }] }
		],
		{}
	);
	const shown = $derived(
		accounts.filter((row) => {
			const kind = filters.get('jenis');
			const status = filters.get('status');
			const matchesStatus = status === null || (status === 'archived') === row.archived;
			return (kind === null || row.kind === kind) && matchesStatus && `${row.code} ${row.name}`.toLowerCase().includes(search.toLowerCase());
		})
	);

	const canManage = $derived(account.permissions.has('ledger.accounts'));
	const columns: Column<Account>[] = [
		{ key: 'code', label: text.code, value: (row) => row.code, align: 'left' },
		{ key: 'name', label: text.account, value: (row) => row.name, align: 'left' },
		{ key: 'kind', label: text.kind, value: (row) => accountKindText[row.kind] ?? row.kind, align: 'left' },
		{ key: 'status', label: text.accountStatus, value: (row) => (row.archived ? text.archived : row.origin === 'system' ? text.systemAccount : row.origin === 'linked' ? text.linkedAccount : ''), align: 'left' }
	];

	async function load(): Promise<void> {
		loading = true;
		problem = '';
		try {
			accounts = await ledgerApi.accounts();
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

<PageHeader title={text.accounts} description={text.accountsDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canManage}<Button label={text.newAccount} icon="plus" variant="primary" href="/pembukuan/akun/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		<ListCard title={text.accountListTitle} {search} searchPlaceholder={text.accountSearch} onsearch={(query) => (search = query)}>
			{#if !loading && shown.length === 0}
				<p class="p-4 text-sm text-brand-muted tablet:p-5">{text.accountNoMatch}</p>
			{:else}
				<DataTable {columns} rows={shown} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/pembukuan/akun/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>
