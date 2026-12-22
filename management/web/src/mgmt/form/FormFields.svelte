<script lang="ts">
	import type { Snippet } from 'svelte';

	/**
	 * Satu kelompok isian halaman form: isian berjajar selama muat dan tiap baris selalu mengisi lebar penuh, berapa pun jumlah isiannya.
	 * Judul hanya diisi bila halaman punya lebih dari satu kelompok; elemen selain isian (teks bantuan, banner, daftar centang) memenuhi lebar.
	 * `choices` dipakai untuk kumpulan kotak centang: kolomnya menyesuaikan lebar dan tiap pilihan tetap utuh.
	 */
	let { title, choices = false, children }: { title?: string; choices?: boolean; children: Snippet } = $props();
</script>

<section class="min-w-0 not-first:mt-8">
	{#if title}<h2 class="mb-3 text-base font-semibold text-brand-ink">{title}</h2>{/if}
	{#if choices}
		<div class="grid grid-cols-[repeat(auto-fill,minmax(min(100%,20rem),1fr))] gap-x-6 gap-y-1">{@render children()}</div>
	{:else}
		<div class="flex flex-wrap gap-x-6 gap-y-4 *:min-w-0 *:flex-[1_1_16rem] [&>:not(div)]:basis-full [&>[role]]:basis-full [&>.flex-wrap]:basis-full">{@render children()}</div>
	{/if}
</section>
