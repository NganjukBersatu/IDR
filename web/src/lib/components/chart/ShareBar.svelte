<script lang="ts">
	import { dynamicStyle } from '$lib/motion/actions';
	import { tones, type Tone } from '../card/tone';

	// fill: selebar wadahnya; false bila lebarnya diberi lewat class (di samping angka), supaya w-full tidak menimpa lebar itu dan angkanya tidak terhimpit.
	// tone hanya untuk bar yang bermakna status (misalnya terlambat); tanpa tone bar memakai warna grafik pertama.
	let { value, tone, fill = true, class: className = '' }: { value: number; tone?: Tone | undefined; fill?: boolean; class?: string } = $props();

	const width = $derived(Math.min(100, Math.max(0, value)));
</script>

<div class="h-2 rounded-full bg-brand-tint {fill ? 'w-full' : ''} {className}" role="presentation">
	<div class="h-2 rounded-full {tone ? `bg-current ${tones[tone].line}` : 'bg-chart-1'}" use:dynamicStyle={{ width: `${width}%` }}></div>
</div>
