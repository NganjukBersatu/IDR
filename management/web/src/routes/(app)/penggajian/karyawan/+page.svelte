<script lang="ts">
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate } from '$lib/date/range';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { employeesApi, type Employee } from '$mgmt/payroll/api';
	import { payTermsLabel } from '$mgmt/payroll/pay-terms';
	import { employeeText as text } from '$mgmt/text';

	let rows = $state<Employee[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let show = $state('active');
	let search = $state('');
	const filters = pageFilters({
		month: false,
		extra: [
			{
				key: 'employee-show',
				label: text.show,
				options: [
					{ value: 'active', label: text.showActive },
					{ value: 'all', label: text.showAll }
				],
				empty: 'active',
				read: () => show,
				write: (value) => (show = value)
			}
		]
	});
	let request = 0;

	const canManage = $derived(account.permissions.has('payroll.manage'));
	const outlets = $derived(account.me?.outlets ?? []);
	const branchName = (outletId: string): string => outlets.find((outlet) => outlet.id === outletId)?.name ?? '';
	const columns: Column<Employee>[] = [
		{ key: 'name', label: text.name, value: (row) => row.name, align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => branchName(row.outlet_id), align: 'left' },
		{
			key: 'terms',
			label: text.payTerms,
			value: (row) => (row.left_on ? format(text.statusLeft, { date: formatDate(row.left_on) }) : row.current_pay_terms ? payTermsLabel(row.current_pay_terms) : text.notSet),
			align: 'left',
			class: (row) => (!row.left_on && !row.current_pay_terms ? 'font-semibold text-danger-700' : '')
		}
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await employeesApi.list(ledgerFilter.range.outlet_id ?? null, show === 'all', search, more ? nextToken : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.employees] : page.employees;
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
		void show;
		void ledgerFilter.range.outlet_id;
		void search;
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canManage}<Button label={text.add} icon="user-plus" variant="primary" href="/penggajian/karyawan/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else}
		<ListCard title={text.listTitle} {search} searchPlaceholder={text.searchPlaceholder} onsearch={(query) => (search = query)}>
			{#if !loading && rows.length === 0}
				<div class="p-4 tablet:p-5">
					{#if search}
						<p class="text-sm text-brand-muted">{text.noMatch}</p>
					{:else}
						<p class="text-base font-semibold">{text.noEmployees}</p>
						{#if canManage}<p class="mt-1 text-sm text-brand-muted">{text.noEmployeesHint}</p>{/if}
					{/if}
				</div>
			{:else}
				<DataTable unit="karyawan" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/penggajian/karyawan/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>
