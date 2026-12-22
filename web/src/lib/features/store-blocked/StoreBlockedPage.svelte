<script lang="ts">
	import Card from '$lib/components/card/Card.svelte';
	import type { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';

	/** Halaman netral tanpa menu dan data: toko ditangguhkan atau alamatnya tidak terdaftar, jadi tidak ada yang bisa dibuka. */
	let { error }: { error: ApiError } = $props();
	const message = $derived(userMessage(error));
</script>

<svelte:head><title>{message}</title></svelte:head>

<main class="mx-auto flex min-h-dvh max-w-lg flex-col justify-center gap-4 px-4 py-10">
	<Card>
		<div class="flex flex-col items-start gap-3" role="alert">
			<i class="ti ti-building-store text-3xl text-brand-faint" aria-hidden="true"></i>
			<p class="text-sm leading-6 text-brand-muted">{message}</p>
		</div>
	</Card>
</main>
