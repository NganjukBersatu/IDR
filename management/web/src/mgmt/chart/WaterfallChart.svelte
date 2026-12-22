<script lang="ts">
	import { CustomChart } from 'echarts/charts';
	import * as echarts from 'echarts/core';
	import Chart from '$lib/components/chart/Chart.svelte';
	import { baseChartOptions, chartInk, chartPalette } from '$lib/charts/theme';
	import { formatRupiahShort } from '$lib/format/currency';

	/** total: batang berdiri dari nol (pendapatan, laba); selain itu batang menambah atau mengurangi angka sebelumnya. */
	type Step = { label: string; value: number; total?: boolean };

	let { steps, label, period, valueText }: { steps: Step[]; label: string; period: string; valueText: (value: number) => string } = $props();

	// Web admin belum mendaftarkan seri bebas bentuk; batang jembatan butuh awal dan akhir sendiri, termasuk saat melewati nol.
	echarts.use([CustomChart]);

	const MAX_BAR_WIDTH = 56;
	const LABEL_GAP = 6;
	const palette = chartPalette();

	const bars = $derived.by(() => {
		let running = 0;
		return steps.map((step) => {
			const start = step.total ? 0 : running;
			const end = step.total ? step.value : running + step.value;
			running = end;
			const color = step.total ? (end < 0 ? palette.expense : palette.income) : step.value < 0 ? palette.expense : palette.income;
			const sign = step.total ? '' : step.value < 0 ? '− ' : '+ ';
			return { start, end, color, text: `${sign}${formatRupiahShort(Math.abs(step.value))}` };
		});
	});

	type RenderApi = { value: (dimension: number) => number; coord: (point: number[]) => number[]; size: (span: number[]) => number[] };

	const options = $derived.by(() => {
		const base = baseChartOptions();
		const ink = chartInk();
		return {
			...base,
			legend: { show: false },
			tooltip: { show: false },
			grid: { ...base.grid, top: 24 },
			xAxis: { ...base.xAxis, data: steps.map((step) => step.label), axisLabel: { ...base.xAxis.axisLabel, interval: 0, hideOverlap: true } },
			yAxis: { ...base.yAxis, splitNumber: 3 },
			series: [
				{
					type: 'custom' as const,
					silent: true,
					encode: { x: 0, y: [1, 2] },
					data: bars.map((bar, index) => [index, bar.start, bar.end]),
					renderItem: (params: { dataIndex: number }, api: RenderApi) => {
						const bar = bars[params.dataIndex];
						if (!bar) return null;
						const from = api.coord([api.value(0), bar.start]);
						const to = api.coord([api.value(0), bar.end]);
						const width = Math.min((api.size([1, 0])[0] ?? 0) * 0.55, MAX_BAR_WIDTH);
						const top = Math.min(from[1] ?? 0, to[1] ?? 0);
						const height = Math.max(Math.abs((from[1] ?? 0) - (to[1] ?? 0)), 2);
						const x = (to[0] ?? 0) - width / 2;
						// Garis putus menyambung ujung batang ini ke batang berikutnya, supaya terbaca bahwa potongan biaya diambil dari batang sebelumnya.
						const next = params.dataIndex < bars.length - 1 ? api.coord([api.value(0) + 1, bar.end]) : null;
						const link = next ? [{ type: 'line', shape: { x1: x + width, y1: to[1] ?? 0, x2: (next[0] ?? 0) - width / 2, y2: to[1] ?? 0 }, style: { stroke: ink.muted, lineWidth: 1, lineDash: [4, 3] } }] : [];
						return {
							type: 'group',
							children: [
								...link,
								{ type: 'rect', shape: { x, y: top, width, height, r: 4 }, style: { fill: bar.color } },
								{ type: 'text', style: { text: bar.text, x: to[0] ?? 0, y: top - LABEL_GAP, align: 'center', verticalAlign: 'bottom', fill: ink.primary, fontSize: 11, fontWeight: 600 } }
							]
						};
					}
				}
			]
		};
	});
	const summary = $derived(`${label}. ${steps.map((step) => `${step.label}: ${valueText(step.value)}`).join(', ')}`);
</script>

<Chart {options} label={summary} {period} class="h-64 laptop:h-72" />
