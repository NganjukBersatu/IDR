<script lang="ts">
	import { page } from '$app/state';
	import type { Snippet } from 'svelte';
	import { controlText } from '$lib/text/controls';
	import { format } from '$lib/text/format';
	import { headerExtra } from './header-extra';

	/** The top of a page that has a trail: the trail to this page, then its title and one line of explanation, plain on the page, with the actions beside the title. */
	let {
		title,
		description,
		items,
		badge,
		actions
	}: {
		title: string;
		description?: string;
		items: { label: string; href?: string }[];
		/** A status shown beside the title. */
		badge?: Snippet;
		actions?: Snippet;
	} = $props();

	const extra = headerExtra();
</script>

<svelte:head><title>{format(controlText.pageTitleWithBrand, { title: title, brand: page.data.brand.name })}</title></svelte:head>

<header class="flex flex-col gap-4">
	<nav aria-label={controlText.breadcrumb}>
		<ol class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
			{#each items as item, index (index)}
				{@const last = index === items.length - 1}
				<li class="flex min-w-0 items-center gap-2">
					{#if index > 0}<i class="ti ti-chevron-right text-brand-faint" aria-hidden="true"></i>{/if}
					{#if last}
						<span aria-current="page" class="truncate font-semibold text-brand-ink">{item.label}</span>
					{:else if item.href}
						<a href={item.href} class="truncate font-semibold text-brand-muted hover:text-brand hover:underline">{item.label}</a>
					{:else}
						<span class="truncate font-semibold text-brand-muted">{item.label}</span>
					{/if}
				</li>
			{/each}
		</ol>
	</nav>
	<div class="flex flex-col gap-3 tablet:flex-row tablet:items-start tablet:justify-between">
		<div class="min-w-0">
			<div class="flex flex-wrap items-center gap-3">
				<h1 class="text-xl font-bold text-brand-ink">{title}</h1>
				{#if badge}{@render badge()}{/if}
			</div>
			<!-- Garis judul yang sama dengan PageHeader. -->
			<span class="mt-1.5 block h-1.5 w-12 rounded-full bg-brand-mark" aria-hidden="true"></span>
			{#if description}
				<p class="mt-0.5 max-w-3xl text-xs leading-5 text-brand-muted">{description}</p>
			{/if}
		</div>
		{#if actions || extra}
			<div class="flex shrink-0 flex-wrap items-center gap-2">{@render extra?.()}{@render actions?.()}</div>
		{/if}
	</div>
</header>
