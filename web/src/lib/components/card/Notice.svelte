<script lang="ts">
	import type { Snippet } from 'svelte';
	import EmptyIllustration, { type EmptyIllustrationKind } from './EmptyIllustration.svelte';

	let {
		text,
		title,
		illustration = 'list',
		loading = false,
		class: className = '',
		children
	}: {
		text: string;
		/** A short heading for an empty state; it names what is missing, the text says what to do next. */
		title?: string;
		/** Gambar keadaan kosong utama (yang ber-title), sesuai topik yang kosong. */
		illustration?: EmptyIllustrationKind;
		loading?: boolean;
		class?: string;
		/** The one action that leads out of an empty state, such as a button that adds the first item. */
		children?: Snippet;
	} = $props();
</script>

{#if loading}
	<p class="flex items-center justify-center gap-2 py-6 text-center text-sm text-brand-muted {className}">
		<i class="ti ti-loader-2 animate-spin" aria-hidden="true"></i>
		{text}
	</p>
{:else}
	<div class="flex items-center gap-4 px-4 py-6 tablet:px-5 {className}">
		{#if title}
			<!-- Keadaan kosong utama diberi gambar kecil sesuai topiknya, supaya terasa disengaja, bukan halaman rusak. -->
			<EmptyIllustration kind={illustration} />
		{/if}
		<div class="flex min-w-0 flex-col items-start gap-1">
			{#if title}<p class="text-base font-semibold text-brand-ink">{title}</p>{/if}
			<p class="max-w-prose text-sm text-brand-muted">{text}</p>
			{#if children}<div class="mt-3">{@render children()}</div>{/if}
		</div>
	</div>
{/if}
