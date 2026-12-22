<script lang="ts">
	import { dynamicStyle } from '$lib/platform/dynamic-style';
	import { onMount } from 'svelte';
	import AppText from '$lib/components/text/AppText.svelte';

	type EChart = {
		setOption: (option: unknown, notMerge?: boolean) => void;
		resize: () => void;
		dispose: () => void;
	};

	/** The single echarts surface of the PWA; colors may be written as theme tokens "var(--color-...)" and are read from app.css. */
	let {
		options,
		label,
		period,
		height,
		width
	}: {
		options: Record<string, unknown>;
		label: string;
		/** The dates the chart covers, shown above it; null only for a chart that is not about a period, such as today's progress ring. */
		period: string | null;
		height: number;
		width?: number;
	} = $props();

	let container: HTMLDivElement;
	let chart: EChart | null = null;

	const TOKEN = /^var\((--[\w-]+)\)$/;
	const SPACED_RGB = /^rgba?\(\s*(\d+)\s+(\d+)\s+(\d+)\s*(?:\/\s*([\d.]+%?))?\s*\)$/;

	// The canvas renderer reads plain colors only. A theme token can hold a formula such as "oklch(from …)", so it is resolved by the browser
	// on a probe inside the chart (scoped tokens apply) and then painted on one canvas pixel, whose bytes give a plain "rgba(…)".
	function resolve(value: unknown, probe: HTMLElement, paint: CanvasRenderingContext2D): unknown {
		if (typeof value === 'string') {
			if (TOKEN.test(value)) {
				probe.style.color = value;
				paint.clearRect(0, 0, 1, 1);
				paint.fillStyle = getComputedStyle(probe).color;
				paint.fillRect(0, 0, 1, 1);
				const [red = 0, green = 0, blue = 0, alpha = 0] = paint.getImageData(0, 0, 1, 1).data;
				return `rgba(${red}, ${green}, ${blue}, ${(alpha / 255).toFixed(3)})`;
			}
			const rgb = SPACED_RGB.exec(value);
			if (!rgb) return value;
			const alpha = rgb[4] === undefined ? 1 : rgb[4].endsWith('%') ? parseFloat(rgb[4]) / 100 : parseFloat(rgb[4]);
			return `rgba(${rgb[1]}, ${rgb[2]}, ${rgb[3]}, ${alpha})`;
		}
		if (Array.isArray(value)) return value.map((item) => resolve(item, probe, paint));
		if (value && typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype) {
			return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, resolve(item, probe, paint)]));
		}
		return value;
	}

	function render(next: Record<string, unknown>) {
		const pixel = document.createElement('canvas');
		pixel.width = 1;
		pixel.height = 1;
		const paint = pixel.getContext('2d', { willReadFrequently: true });
		if (!chart || !container || !paint) return;
		const probe = document.createElement('span');
		probe.hidden = true;
		container.append(probe);
		try {
			chart.setOption(resolve(next, probe, paint), true);
		} finally {
			probe.remove();
		}
	}

	onMount(() => {
		let cancelled = false;
		let observer: ResizeObserver | null = null;

		void (async () => {
			const [core, charts, components, renderers] = await Promise.all([
				import('echarts/core'),
				import('echarts/charts'),
				import('echarts/components'),
				import('echarts/renderers')
			]);
			if (cancelled || !container) return;
			core.use([charts.BarChart, charts.PieChart, charts.GaugeChart, components.GridComponent, components.TooltipComponent, renderers.CanvasRenderer]);
			chart = core.init(container, undefined, { renderer: 'canvas' });
			render(options);
			observer = new ResizeObserver(() => chart?.resize());
			observer.observe(container);
		})();

		return () => {
			cancelled = true;
			observer?.disconnect();
			chart?.dispose();
			chart = null;
		};
	});

	$effect(() => {
		render(options);
	});
</script>

<div class="flex shrink-0 flex-col gap-1" use:dynamicStyle={{ width: width ? `${width}px` : '100%' }}>
	{#if period}
		<AppText role="caption" color="content-muted">{period}</AppText>
	{/if}
	<div bind:this={container} role="img" aria-label={label} class="w-full" use:dynamicStyle={{ height: `${height}px` }}></div>
</div>
