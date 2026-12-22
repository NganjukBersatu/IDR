<script lang="ts">
	import CheckRow from '$lib/components/form/CheckRow.svelte';
	import type { CashierPrints } from '$lib/api/types';
	import { deviceText } from '$lib/text/devices';

	let { value = $bindable() }: { value: CashierPrints } = $props();

	const SLOTS = ['receipt', 'bar', 'kitchen', 'waiter'] as const;
</script>

<div class="flex flex-col gap-1">
	<span class="text-xs font-semibold text-brand-muted">{deviceText.cashierPrintTitle}</span>
	<span class="text-xs text-brand-muted">{deviceText.cashierPrintHint}</span>
	{#each SLOTS as slot (slot)}
		<div class="rounded-md border border-brand-line p-1">
			<CheckRow
				label={deviceText.cashierPrintSlots[slot].label}
				hint={deviceText.cashierPrintSlots[slot].hint}
				checked={value[slot].enabled}
				onchange={() => (value[slot].enabled = !value[slot].enabled)}
			/>
			{#if value[slot].enabled}
				<div class="ml-6">
					<CheckRow
						label={deviceText.cashierPrintCutter}
						hint={deviceText.cashierPrintCutterHint}
						checked={value[slot].has_cutter}
						onchange={() => (value[slot].has_cutter = !value[slot].has_cutter)}
					/>
				</div>
			{/if}
		</div>
	{/each}
</div>
