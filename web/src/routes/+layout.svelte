<script lang="ts">
	import '@tabler/icons-webfont/dist/tabler-icons.min.css';
	import '../app.css';
	import { storeBlocked } from '$lib/api/store-blocked.svelte';
	import StoreBlockedPage from '$lib/features/store-blocked/StoreBlockedPage.svelte';

	let { children } = $props();
</script>

{#if storeBlocked.error}
	<StoreBlockedPage error={storeBlocked.error} />
{:else}
	{@render children()}
{/if}
