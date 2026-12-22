<script lang="ts">
	import FilterButton from '$lib/components/filter/FilterButton.svelte';
	import FilterChips from '$lib/components/filter/FilterChips.svelte';
	import { pageFilters } from '$mgmt/ledger/page-filters.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import PrintButton from '$mgmt/reports/PrintButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatDate, formatRange, shiftDays, todayIso } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { reportApi, type CashFlow, type EquityChanges, type FinancialPosition, type ProfitAndLoss } from '$mgmt/reports/api';
	import { cashFlowLines, equityLines, positionLines, profitAndLossLines } from '$mgmt/reports/lines';
	import Statement from '$mgmt/reports/Statement.svelte';
	import { reportText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	type Bundle = { profit: ProfitAndLoss; equity: EquityChanges; position: FinancialPosition; cash: CashFlow };

	let data = $state<Bundle | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	// Akhir periode; bulan berjalan memakai hari ini supaya tidak membaca tanggal yang belum terjadi.
	const on = $derived.by(() => {
		const monthEnd = shiftDays(ledgerFilter.range.end, -1);
		const today = todayIso();
		return monthEnd < today ? monthEnd : today;
	});
	const businessName = $derived(account.business?.name ?? '');
	const period = $derived(formatRange({ from: ledgerFilter.range.start, to: shiftDays(ledgerFilter.range.end, -1) }));
	const branch = $derived(account.me?.outlets.find((outlet) => outlet.id === ledgerFilter.range.outlet_id)?.name ?? text.allBranches);
	const attention = $derived.by((): string[] => {
		if (!data) return [];
		const items: string[] = [];
		if (Number(data.position.goods_received_unbilled) !== 0) items.push(format(text.noteUnbilled, { amount: formatRupiah(data.position.goods_received_unbilled) }));
		if (!data.position.balanced) items.push(text.noteUnbalanced);
		return items;
	});
	const policies = [text.notePolicyInventory, text.notePolicyAssets, text.notePolicyTax, text.notePolicyPayroll];

	async function load(quiet = false): Promise<void> {
		const mine = ++request;
		if (!quiet) loading = true;
		problem = '';
		try {
			const range = ledgerFilter.range;
			const [profit, equity, position, cash] = await Promise.all([
				reportApi.profitAndLoss(range),
				reportApi.equityChanges(range),
				reportApi.financialPosition(on, range.outlet_id),
				reportApi.cashFlow(range)
			]);
			if (mine === request) data = { profit, equity, position, cash };
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void ledgerFilter.range;
		void on;
		void load();
	});

	const filters = pageFilters();

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load(true)));
</script>

<PageHeader title={text.financialStatements} description={text.financialStatementsDescription}>
	{#snippet actions()}
		<FilterButton {filters} />
		<PrintButton disabled={loading || data === null} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6 print:mt-0">
	<div class="print:hidden"><FilterChips {filters} /></div>
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading && !data}
		<Card><SkeletonList rows={8} /></Card>
	{:else if data}
		<div class="flex flex-col gap-6 {loading ? 'opacity-60' : ''}">
			<div>
				<h2 class="text-xl font-bold">{format(text.statementsFor, { business: businessName, range: period })}</h2>
				<p class="text-sm text-brand-muted">{format(text.statementsBranch, { branch })}</p>
			</div>
			<Card>
				<CardHeader title={text.profitAndLoss} divided />
				<Statement lines={profitAndLossLines(data.profit)} caption={text.profitAndLoss} />
			</Card>
			<Card>
				<CardHeader title={text.equityChanges} divided />
				<Statement lines={equityLines(data.equity)} caption={text.equityChanges} />
			</Card>
			<Card>
				<CardHeader title={format(text.positionAsOf, { date: formatDate(on) })} divided />
				<Statement lines={positionLines(data.position)} caption={text.financialPosition} />
			</Card>
			<Card>
				<CardHeader title={text.cashFlowSummary} divided />
				<Statement lines={cashFlowLines(data.cash)} caption={text.cashFlow} />
			</Card>
			<Card>
				<CardHeader title={text.notesTitle} divided />
				<div class="flex flex-col gap-4 text-base">
					<section>
						<h3 class="font-semibold">1. {text.noteGeneralTitle}</h3>
						<p class="mt-1">{format(text.noteGeneral, { business: businessName, range: period })}</p>
					</section>
					<section>
						<h3 class="font-semibold">2. {text.noteBasisTitle}</h3>
						<p class="mt-1">{text.noteBasis}</p>
					</section>
					<section>
						<h3 class="font-semibold">3. {text.notePoliciesTitle}</h3>
						<ul class="mt-1 list-disc pl-5">
							{#each policies as policy (policy)}<li>{policy}</li>{/each}
						</ul>
					</section>
					<section>
						<h3 class="font-semibold">4. {text.noteAttentionTitle}</h3>
						{#if attention.length === 0}
							<p class="mt-1">{text.noteNoAttention}</p>
						{:else}
							<ul class="mt-1 list-disc pl-5">
								{#each attention as item (item)}<li>{item}</li>{/each}
							</ul>
						{/if}
					</section>
				</div>
			</Card>
		</div>
	{/if}
</div>
