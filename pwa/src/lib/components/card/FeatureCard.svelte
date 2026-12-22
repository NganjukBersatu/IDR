<script lang="ts">
	import { dynamicStyle } from '$lib/platform/dynamic-style';
	import AppIcon from '$lib/components/icon/AppIcon.svelte';
	import type { IconName } from '$lib/theme/icons';

	/** Kartu lebih pendek dari sekian kali tinggi badge memakai susunan berdampingan. */
	const COMPACT_HEIGHT_FACTOR = 2.2;
	const CONTROL = 40;
	const MD = 12;

	/** Kartu satu fitur di permukaan netral: kotak ikon kecil berwarna utama dan judul; seluruh kartu dapat disentuh. */
	let { title, icon, href }: { title: string; icon: IconName; href: string } = $props();

	let height = $state(0);

	const compact = $derived(height < CONTROL * COMPACT_HEIGHT_FACTOR + MD * 2);
</script>

{#snippet badge()}
	<span class="flex shrink-0 items-center justify-center rounded-field border border-primary-ink bg-primary" use:dynamicStyle={{ width: `${CONTROL}px`, height: `${CONTROL}px` }}>
		<AppIcon {icon} tint="on-primary" />
	</span>
{/snippet}

<a {href} class="block size-full overflow-hidden rounded-card border border-divider bg-surface" bind:clientHeight={height}>
	{#if compact}
		<span class="flex size-full items-center gap-2 px-3">
			{@render badge()}
			<span class="text-title text-content">{title}</span>
		</span>
	{:else}
		<span class="flex size-full flex-col justify-between p-3">
			{@render badge()}
			<span class="text-title text-content">{title}</span>
		</span>
	{/if}
</a>
