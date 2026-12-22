<script lang="ts" module>
	/** Satu baris laporan: judul bagian, akun, subtotal, atau hasil akhir (laba, total). */
	export type StatementLine = {
		key: string;
		label: string;
		level: 'heading' | 'row' | 'subtotal' | 'result';
		amount?: string;
		accountId?: string;
	};
</script>

<script lang="ts">
	import { formatRupiah } from '$lib/format/currency';

	let { lines, caption }: { lines: StatementLine[]; caption: string } = $props();

	const rowClass: Record<StatementLine['level'], string> = {
		heading: 'text-base font-semibold text-brand-ink',
		row: 'text-base',
		subtotal: 'border-t border-brand-tint text-base font-semibold',
		result: 'border-t-2 border-brand-line text-lg font-bold'
	};
</script>

<table class="w-full border-collapse">
	<caption class="sr-only">{caption}</caption>
	<tbody>
		{#each lines as line (line.key)}
			{@const negative = Number(line.amount) < 0}
			<tr class={rowClass[line.level]}>
				<th scope="row" class="{line.level === 'heading' ? 'pt-5 pb-1' : 'py-2'} pr-4 text-left font-[inherit] {line.level === 'row' ? 'pl-4 font-normal' : ''}">
					{#if line.accountId}
						<a class="text-brand-ink underline-offset-4 hover:underline" href={`/pembukuan/buku-besar?akun=${line.accountId}`}>{line.label}</a>
					{:else}
						{line.label}
					{/if}
				</th>
				<td class="{line.level === 'heading' ? 'pt-5 pb-1' : 'py-2'} text-right tabular-nums whitespace-nowrap {negative ? 'text-danger-700' : ''}">
					{line.amount === undefined ? '' : formatRupiah(line.amount)}
				</td>
			</tr>
		{/each}
	</tbody>
</table>
