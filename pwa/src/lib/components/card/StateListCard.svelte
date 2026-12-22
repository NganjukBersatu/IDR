<script lang="ts">
	import type { Snippet } from 'svelte';
	import Loadable from '$lib/components/feedback/Loadable.svelte';
	import Notice from '$lib/components/feedback/Notice.svelte';
	import type { EmptyIllustrationKind } from '$lib/components/feedback/EmptyIllustration.svelte';
	import ListCard from './ListCard.svelte';

	/** Kartu daftar yang menangani tiga keadaannya sendiri: memuat (kerangka), kosong (keterangan), dan berisi. */
	let {
		loading,
		empty,
		emptyText,
		emptyIllustration,
		skeletonRows = 3,
		children
	}: { loading: boolean; empty: boolean; emptyText: string; emptyIllustration?: EmptyIllustrationKind; skeletonRows?: number; children: Snippet } = $props();
</script>

<Loadable {loading} rows={skeletonRows}>
	{#if empty}
		<ListCard><Notice text={emptyText} illustration={emptyIllustration} /></ListCard>
	{:else}
		<ListCard>{@render children()}</ListCard>
	{/if}
</Loadable>
