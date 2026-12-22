<script lang="ts">
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { listTitles } from '$mgmt/text';
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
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
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { payrollRunsApi, type RunSummary } from '$mgmt/payroll/api';
	import { runStatus } from '$mgmt/payroll/run-status';
	import { payrollText as text, runStatusText } from '$mgmt/text';

	let rows = $state<RunSummary[]>([]);
	let nextToken = $state('');
	let loading = $state(true);
	let loadingMore = $state(false);
	let problem = $state('');
	let request = 0;

	const canManage = $derived(account.permissions.has('payroll.manage'));
	const outlets = $derived(account.me?.outlets ?? []);
	const branchName = (outletId: string): string => outlets.find((outlet) => outlet.id === outletId)?.name ?? '';
	const columns: Column<RunSummary>[] = [
		{ key: 'period', label: text.period, value: (row) => `${formatDate(row.period_start)} – ${formatDate(row.period_end)}`, align: 'left' },
		{ key: 'branch', label: text.branch, value: (row) => branchName(row.outlet_id), align: 'left' },
		{
			key: 'status',
			label: text.status,
			value: (row) => (row.status === 'draft' && row.incomplete_count > 0 ? format(text.incomplete, { count: row.incomplete_count }) : (runStatusText[runStatus(row)] ?? row.status)),
			align: 'left',
			class: (row) => (row.status === 'draft' && row.incomplete_count > 0 ? 'text-danger-700' : '')
		},
		{ key: 'employees', label: text.employees, value: (row) => String(row.employee_count), align: 'right' },
		{ key: 'net', label: text.totalNet, value: (row) => formatRupiah(row.total_net), align: 'right' },
		{ key: 'remaining', label: text.remaining, value: (row) => (row.status === 'approved' ? formatRupiah(String(Number(row.total_net) - Number(row.paid_amount))) : '-'), align: 'right' }
	];

	async function load(more = false): Promise<void> {
		const mine = ++request;
		if (more) loadingMore = true;
		else loading = true;
		problem = '';
		try {
			const page = await payrollRunsApi.list(ledgerFilter.range.outlet_id ?? null, more ? nextToken : null);
			if (mine !== request) return;
			rows = more ? [...rows, ...page.runs] : page.runs;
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
		void load();
	});

	const filters = pageFilters({ month: false });
</script>

<PageHeader title={text.runs} description={text.runsDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		{#if canManage}<Button label={text.newRun} icon="calculator" variant="primary" href="/penggajian/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<FilterChips {filters} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && rows.length === 0}
		<Card>
			<p class="text-base font-semibold">{text.noRuns}</p>
			{#if canManage}<p class="mt-1 text-sm text-brand-muted">{text.noRunsHint}</p>{/if}
		</Card>
	{:else}
		<ListCard title={listTitles.payRuns}>
			<DataTable unit="proses gaji" more={!!nextToken} onmore={() => load(true)} {columns} {rows} rowKey={(row) => row.id} {loading} onopen={(row) => void goto(`/penggajian/${row.id}`)} />
		</ListCard>
	{/if}
</div>
