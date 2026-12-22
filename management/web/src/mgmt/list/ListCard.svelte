<script lang="ts">
	import type { Snippet } from 'svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import SearchBox from '$lib/components/filter/SearchBox.svelte';

	/** Kartu daftar seperti di web admin: judul, kotak cari bila diminta, lalu isinya. */
	let {
		title,
		description,
		search = '',
		searchPlaceholder,
		onsearch,
		children
	}: {
		title: string;
		description?: string;
		search?: string;
		searchPlaceholder?: string;
		onsearch?: (query: string) => void;
		children: Snippet;
	} = $props();
</script>

<Card flush>
	<CardHeader divided {title} {description} />
	{#if searchPlaceholder}
		<div class="border-b border-brand-line px-4 py-3 tablet:px-5">
			<SearchBox value={search} placeholder={searchPlaceholder} label={searchPlaceholder} explain={false} onsearch={(query) => onsearch?.(query.trim())} />
		</div>
	{/if}
	{@render children()}
</Card>
