<script lang="ts">
	import { page } from '$app/state';
	import type { Snippet } from 'svelte';
	import { controlText } from '$lib/text/controls';
	import { format } from '$lib/text/format';
	import { headerExtra } from './header-extra';

	let {
		title,
		description,
		leading,
		actions,
		class: className = ''
	}: {
		title: string;
		description?: string;
		leading?: Snippet;
		actions?: Snippet;
		class?: string;
	} = $props();

	const extra = headerExtra();
</script>

<svelte:head><title>{format(controlText.pageTitleWithBrand, { title: title, brand: page.data.brand.name })}</title></svelte:head>

<header class="flex flex-col gap-3 tablet:flex-row tablet:items-center tablet:justify-between {className}">
	<div class="flex min-w-0 items-center gap-3">
		{#if leading}
			{@render leading()}
		{/if}
		<div class="min-w-0">
			<h1 class="text-xl font-bold text-brand-ink wrap-break-word">{title}</h1>
			<!-- Garis warna utama di bawah judul, sama dengan judul halaman masuk. -->
			<span class="mt-1.5 block h-1.5 w-12 rounded-full bg-brand-mark" aria-hidden="true"></span>
			{#if description}
				<p class="mt-0.5 max-w-3xl text-xs leading-5 text-brand-muted">{description}</p>
			{/if}
		</div>
	</div>

	{#if actions || extra}
		<!-- Judul dan tombol sama-sama boleh turun baris, supaya judul (misalnya nomor nota) tidak pernah terpotong. -->
		<div class="flex min-w-min! flex-wrap items-center gap-2 tablet:justify-end">
			{@render extra?.()}
			{@render actions?.()}
		</div>
	{/if}
</header>
