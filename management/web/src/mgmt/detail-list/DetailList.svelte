<script lang="ts" module>
	/** Satu baris rincian; strong menebalkan angka penting seperti sisa tagihan, danger menandai yang perlu perhatian. */
	export type Detail = { label: string; value: string; strong?: boolean; danger?: boolean };
</script>

<script lang="ts">
	let { details }: { details: Detail[] } = $props();
</script>

<dl class="grid grid-cols-1 gap-x-6 gap-y-3 text-base tablet:grid-cols-[minmax(10rem,auto)_1fr]">
	{#each details as detail (detail.label)}
		<dt class="text-sm text-brand-muted tablet:text-base">{detail.label}</dt>
		<dd class="-mt-2 wrap-break-word tablet:mt-0 {detail.strong ? 'font-semibold' : ''} {detail.danger ? 'text-danger-700' : 'text-brand-ink'}">{detail.value}</dd>
	{/each}
</dl>
