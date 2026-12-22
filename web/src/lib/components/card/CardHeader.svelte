<script lang="ts">
	import type { Snippet } from 'svelte';
	import IconTile from './IconTile.svelte';
	import type { Tone } from './tone';

	let {
		title,
		description,
		icon,
		tone = 'brand',
		actions,
		divided = false,
		class: className = ''
	}: {
		title: string;
		description?: string;
		icon?: string;
		tone?: Tone;
		actions?: Snippet;
		divided?: boolean;
		class?: string;
	} = $props();
</script>

<header class="flex items-start justify-between gap-3 {divided ? 'border-b border-brand-line p-4 tablet:p-5' : ''} {className}">
	<div class="min-w-0">
		<!-- Batang hias hanya bila tidak ada kotak ikon, supaya satu kepala kartu tidak memakai dua aksen. -->
		<h2 class="flex items-center gap-2 font-semibold text-brand-ink">{#if !icon}<span class="h-4 w-1.5 shrink-0 rounded-full bg-brand-mark" aria-hidden="true"></span>{/if}{title}</h2>
		{#if description}
			<p class="mt-1 text-xs text-brand-muted">{description}</p>
		{/if}
	</div>
	<div class="flex shrink-0 items-center gap-2">
		{#if actions}
			{@render actions()}
		{/if}
		{#if icon}
			<IconTile {icon} {tone} size="sm" />
		{/if}
	</div>
</header>
