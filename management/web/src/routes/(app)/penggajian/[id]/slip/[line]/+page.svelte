<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { payrollRunsApi, type Run, type RunItem } from '$mgmt/payroll/api';
	import { missingInputText, payrollText as text } from '$mgmt/text';

	const ITEM_GROUPS: { kind: RunItem['kind']; label: string }[] = [
		{ kind: 'earning', label: text.earnings },
		{ kind: 'deduction', label: text.deductions }
	];

	let run = $state<Run | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	const runId = $derived(page.params.id ?? '');
	const lineId = $derived(page.params.line ?? '');
	const line = $derived(run?.lines.find((candidate) => candidate.id === lineId) ?? null);
	const summary = $derived.by((): Detail[] => {
		if (!run || !line) return [];
		return [
			{ label: text.period, value: `${formatDate(run.period_start)} – ${formatDate(run.period_end)}` },
			{ label: text.earnings, value: formatRupiah(line.earnings) },
			{ label: text.deductions, value: formatRupiah(line.deductions) },
			{ label: text.netPay, value: formatRupiah(line.net_pay), strong: true }
		];
	});
	const groups = $derived(
		ITEM_GROUPS.map((group) => ({
			...group,
			details: (line?.items ?? [])
				.filter((item) => item.kind === group.kind)
				.map((item): Detail => ({ label: item.quantity ? `${item.label} × ${item.quantity}` : item.label, value: formatRupiah(item.amount) }))
		})).filter((group) => group.details.length > 0)
	);

	async function load(): Promise<void> {
		const mine = ++request;
		loading = true;
		problem = '';
		try {
			const found = await payrollRunsApi.get(runId);
			if (mine === request) run = found;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	$effect(() => {
		void runId;
		void load();
	});
</script>

<PageHeader title={line?.employee_name ?? text.slips}>
	{#snippet leading()}
		<Button label={text.backToRun} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto(`/penggajian/${runId}`)} />
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading || !run}
		<Card><SkeletonList rows={6} /></Card>
	{:else if !line}
		<Banner tone="warning" icon="alert-triangle">{text.slipNotFound}</Banner>
	{:else}
		{#if line.missing.length > 0}
			<Banner tone="warning" icon="alert-triangle" title={text.slipMissingTitle}>
				<ul class="flex flex-col gap-1">
					{#each line.missing as code (code)}<li>{missingInputText[code] ?? code}</li>{/each}
				</ul>
				{#snippet action()}
					<Button label={text.fixEmployee} icon="user" href={`/penggajian/karyawan/${line.employee_id}`} />
				{/snippet}
			</Banner>
		{/if}
		<Card>
			<CardHeader title={text.summary} />
			<div class="mt-4"><DetailList details={summary} /></div>
		</Card>
		{#each groups as group (group.kind)}
			<Card>
				<CardHeader title={group.label} />
				<div class="mt-4"><DetailList details={group.details} /></div>
			</Card>
		{/each}
	{/if}
</div>
