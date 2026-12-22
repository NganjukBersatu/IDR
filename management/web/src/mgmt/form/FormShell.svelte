<script lang="ts">
	import type { Snippet } from 'svelte';

	/** Membungkus form satu halaman: Enter di kolom isian menyimpan, kecuali dropdown terbuka atau fokus di tombol. */
	let { busy = false, onsubmit, children }: { busy?: boolean; onsubmit: () => void; children: Snippet } = $props();

	const TEXT_TYPES = new Set(['text', 'tel', 'date', 'number', 'email', 'search', 'url', 'month', 'time']);

	function pressed(event: KeyboardEvent): void {
		if (event.key !== 'Enter' || event.defaultPrevented || event.isComposing) return;
		const target = event.target;
		if (!(target instanceof HTMLInputElement) || !TEXT_TYPES.has(target.type)) return;
		if (target.getAttribute('aria-expanded') === 'true' || target.closest('[role="listbox"], [role="dialog"]')) return;
		event.preventDefault();
		if (!busy) onsubmit();
	}
</script>

<form novalidate onsubmit={(event) => event.preventDefault()}>
	<div role="presentation" onkeydown={pressed}>{@render children()}</div>
</form>
