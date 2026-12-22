<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api';
	import type { MisplacedOpenings } from '$lib/api/types';
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { formatDate, formatDayMonth } from '$lib/date/range';
	import { formatNumber } from '$lib/format/currency';
	import { actionText } from '$lib/text/actions';
	import { format } from '$lib/text/format';
	import { ingredientCountText } from '$lib/text/ingredient-counts';

	let { outletId, branchName, onclose, onsettled }: { outletId: string; branchName: string; onclose: () => void; onsettled: () => void } = $props();

	let data = $state<MisplacedOpenings | null>(null);
	let loadError = $state('');
	let error = $state('');
	let busy = $state(false);
	const start = $derived(data ? formatDate(data.start) : '');
	const days = (list: string[]): string => list.map(formatDayMonth).join(', ');

	async function load(): Promise<void> {
		loadError = '';
		try {
			data = await api.ingredientCounts.misplacedOpenings(outletId);
		} catch (failure) {
			loadError = userMessage(failure, ingredientCountText.misplacedLoadFailed);
		}
	}

	async function settle(): Promise<void> {
		if (busy || !data) return;
		busy = true;
		error = '';
		try {
			const { settled } = await api.ingredientCounts.settleMisplacedOpenings(outletId);
			toast.show(format(ingredientCountText.misplacedSettled, { count: formatNumber(settled, 0), start }));
			onsettled();
		} catch (failure) {
			error = userMessage(failure, ingredientCountText.misplacedSettleFailed);
		} finally {
			busy = false;
		}
	}

	onMount(() => void load());
</script>

<Modal open title={ingredientCountText.misplacedDialogTitle} description={branchName} {busy} {onclose}>
	{#if loadError}
		<p class="rounded-lg border border-danger-200 bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">{loadError}</p>
	{:else if !data}
		<Notice text={ingredientCountText.misplacedLoading} />
	{:else if data.items.length === 0}
		<Notice text={ingredientCountText.misplacedNone} />
	{:else}
		<p class="text-control leading-5 text-brand-muted">{format(ingredientCountText.misplacedDialogIntro, { start })}</p>
		<ul class="mt-3 divide-y divide-brand-line rounded-lg border border-brand-line">
			{#each data.items as item (item.ingredient_id)}
				<li class="flex items-center justify-between gap-3 px-3 py-2.5 text-sm">
					<span class="flex min-w-0 flex-col">
						<span class="font-medium text-brand-ink">{item.name}</span>
						<span class="text-xs text-brand-muted">{format(ingredientCountText.misplacedRowMeta, { days: days(item.days), start })}</span>
					</span>
					<span class="shrink-0 text-right font-semibold tabular-nums text-brand-ink">{formatNumber(item.entered)} {item.unit ?? ''}</span>
				</li>
			{/each}
		</ul>
		{#if error}
			<p class="mt-3 rounded-lg border border-danger-200 bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">{error}</p>
		{/if}
	{/if}
	{#snippet footer()}
		{#if loadError}
			<Button label={actionText.retry} onclick={() => void load()} />
		{/if}
		<Button label={actionText.cancel} disabled={busy} onclick={onclose} />
		{#if data && data.items.length > 0}
			<Button label={busy ? actionText.processing : format(ingredientCountText.misplacedConfirm, { start })} variant="primary" disabled={busy} onclick={() => void settle()} />
		{/if}
	{/snippet}
</Modal>
