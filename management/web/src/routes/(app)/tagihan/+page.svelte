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
	import { formatDate, todayIso } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { payablesApi, suppliersApi, type Payable, type PayableKind, type StatusFilter } from '$mgmt/payables/api';
	import { payableFilter } from '$mgmt/payables/filter.svelte';
	import { payableKindText, payableStatusText, payableText as text } from '$mgmt/text';

	// shortcut: nama pemasok dibaca dari 100 pemasok pertama; pakai pencarian pemasok di server bila jumlahnya melewati itu.
	const SUPPLIER_NAMES_LIMIT = 100;
	const STATUSES: StatusFilter[] = ['open', 'paid', 'void', 'all'];
	const KINDS: PayableKind[] = ['bill', 'purchase'];

	let rows = $state<Payable[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let suppliers = $state<Map<string, string>>(new Map());
	let request = 0;

	const today = todayIso();
	const canRecord = $derived(account.permissions.has('payable.record'));
	const outlets = $derived(account.me?.outlets ?? []);
	const overdue = (row: Payable): boolean => row.due_date !== null && row.due_date < today && (row.status === 'unpaid' || row.status === 'partial');
	const statusOptions = STATUSES.map((value) => ({ value, label: payableStatusText[value] ?? value }));
	const kindOptions = KINDS.map((value) => ({ value, label: payableKindText[value] ?? value }));
	let search = $state('');
	const filters = pageFilters({
		month: false,
		extra: [
			{ key: 'payable-status', label: text.status, options: statusOptions, empty: 'open', read: () => payableFilter.status, write: (value) => (payableFilter.status = value as StatusFilter) },
			{ key: 'payable-kind', label: text.kind, options: kindOptions, read: () => payableFilter.kind, write: (value) => (payableFilter.kind = value as PayableKind | '') }
		]
	});

	const columns: Column<Payable>[] = [
		{ key: 'due', label: text.dueDate, value: (row) => (row.due_date ? formatDate(row.due_date) : text.noDueDate), align: 'left', class: (row) => (overdue(row) ? 'font-semibold text-danger-700' : '') },
		{ key: 'memo', label: text.memo, value: (row) => row.description, align: 'left' },
		{ key: 'supplier', label: text.supplier, value: (row) => (row.supplier_id ? (suppliers.get(row.supplier_id) ?? '') : text.noSupplier), align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => outlets.find((outlet) => outlet.id === row.outlet_id)?.name ?? '', align: 'left' },
		{ key: 'status', label: text.status, value: (row) => (overdue(row) ? text.overdue : (payableStatusText[row.status] ?? row.status)), align: 'left', class: (row) => (overdue(row) ? 'text-danger-700' : '') },
		{ key: 'remaining', label: text.remaining, value: (row) => formatRupiah(row.remaining_amount), align: 'right' }
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const filter = { status: payableFilter.status, kind: payableFilter.kind || null, outlet_id: ledgerFilter.range.outlet_id, supplier_id: null, q: search };
			const page = await payablesApi.list(filter, more ? nextToken : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.payables] : page.payables;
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

	async function loadSuppliers(): Promise<void> {
		try {
			const page = await suppliersApi.list(false, null, SUPPLIER_NAMES_LIMIT);
			suppliers = new Map(page.suppliers.map((supplier) => [supplier.id, supplier.name]));
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	$effect(() => {
		void payableFilter.status;
		void payableFilter.kind;
		void ledgerFilter.range.outlet_id;
		void search;
		void load();
	});

	$effect(() => {
		void loadSuppliers();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canRecord}<Button label={text.newPayable} icon="plus" variant="primary" href="/tagihan/baru" />{/if}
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
						<p class="text-base font-semibold">{text.noPayables}</p>
						<p class="mt-1 text-sm text-brand-muted">{text.noPayablesHint}</p>
					{/if}
				</div>
			{:else}
				<DataTable unit="tagihan" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/tagihan/${row.id}`)} />
			{/if}
		</ListCard>
	{/if}
</div>
