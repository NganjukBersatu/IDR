<script lang="ts">
	import { PieChart } from 'echarts/charts';
	import * as echarts from 'echarts/core';
	import Chart from '$lib/components/chart/Chart.svelte';
	import { chartCategories, chartInk } from '$lib/charts/theme';
	import { dynamicStyle } from '$lib/motion/actions';

	let { slices, valueText, label, period }: { slices: { label: string; value: number }[]; valueText: (value: number) => string; label: string; period: string } = $props();

	// Bentuk donat mengikuti DonutChart PWA; web admin belum mendaftarkan jenis seri ini.
	echarts.use([PieChart]);

	const colors = chartCategories();
	const colorOf = (index: number): string => colors[index % colors.length] ?? '';
	const total = $derived(slices.reduce((sum, slice) => sum + slice.value, 0));
	const percent = (value: number): string => `${Math.round((value / total) * 100)}%`;
	const options = $derived({
		tooltip: { show: false },
		series: [
			{
				type: 'pie',
				radius: ['55%', '100%'],
				silent: true,
				padAngle: slices.length > 1 ? 2 : 0,
				label: { show: false },
				data: slices.map((slice, index) => ({ name: slice.label, value: slice.value, itemStyle: { color: colorOf(index), borderColor: chartInk().surface } }))
			}
		]
	});
	const summary = $derived(`${label}. ${slices.map((slice) => `${slice.label}: ${valueText(slice.value)}`).join(', ')}`);
</script>

<div class="mt-4 flex flex-wrap items-center gap-6">
	<div class="w-44 shrink-0">
		<Chart {options} label={summary} {period} height={176} />
	</div>
	<ul class="flex min-w-0 flex-1 flex-col gap-2 text-base">
		{#each slices as slice, index (slice.label)}
			<li class="flex items-center gap-2">
				<span class="size-3 shrink-0 rounded-sm" use:dynamicStyle={{ 'background-color': colorOf(index) }}></span>
				<span class="min-w-0 flex-1">{slice.label}</span>
				<span class="text-right tabular-nums">{valueText(slice.value)} <span class="text-brand-muted">({percent(slice.value)})</span></span>
			</li>
		{/each}
	</ul>
</div>
