<script lang="ts">
	import AppIcon from '$lib/components/icon/AppIcon.svelte';
	import AppText from '$lib/components/text/AppText.svelte';
	import { storeBlockedText } from '$lib/failure/failure';
	import type { StoreBlockCode } from '$lib/platform/store-blocked.svelte';

	/** Layar netral tanpa menu dan data: toko ditangguhkan atau alamatnya tidak terdaftar, jadi tidak ada yang bisa dibuka. */
	let { code }: { code: StoreBlockCode } = $props();
	const message = $derived(storeBlockedText(code));
</script>

<svelte:head><title>{message}</title></svelte:head>

<div class="fixed inset-0 z-[100] flex items-center justify-center bg-background p-6">
	<main class="flex w-full max-w-[360px] flex-col items-center gap-4 text-center" role="alert">
		<AppIcon icon="BuildingStore" tint="content-muted" size={48} />
		<AppText role="body" color="content-muted" align="center">{message}</AppText>
	</main>
</div>
