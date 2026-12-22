<script lang="ts">
	import type { Snippet } from 'svelte';

	/** Satu isian yang memakai lebar penuh kelompoknya, misalnya keterangan, catatan, atau nama. */
	let { children }: { children: Snippet } = $props();
</script>

<div class="basis-full!">{@render children()}</div>
