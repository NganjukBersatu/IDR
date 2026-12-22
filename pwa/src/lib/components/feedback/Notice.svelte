<script lang="ts">
	import EmptyIllustration, { type EmptyIllustrationKind } from './EmptyIllustration.svelte';

	/** Keterangan keadaan kosong, memuat, atau gagal; satu kalimat di tengah, atau bersama gambar topiknya untuk keadaan kosong utama halaman. */
	let { text, illustration, class: className = '' }: { text: string; illustration?: EmptyIllustrationKind; class?: string } = $props();
</script>

{#if illustration}
	<div class="flex w-full items-center gap-4 px-4 py-6 {className}">
		<EmptyIllustration kind={illustration} />
		<p class="text-body m-0 min-w-0 flex-1 text-content-muted">{text}</p>
	</div>
{:else}
	<p class="text-body m-0 w-full py-6 text-center text-content-muted {className}">{text}</p>
{/if}
