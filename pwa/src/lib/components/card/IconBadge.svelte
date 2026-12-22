<script lang="ts">
	import AppIcon from '$lib/components/icon/AppIcon.svelte';
	import type { IconName } from '$lib/theme/icons';

	/** Ikon di dalam lingkaran berlatar muda, untuk penanda jenis pada baris daftar; dengan [accent] menjadi kotak kecil berwarna utama, satu-satunya aksen di kartu angka. */
	let { icon, accent = false }: { icon: IconName; accent?: boolean } = $props();
</script>

{#if accent}
	<span class="flex size-[var(--space-compact)] shrink-0 items-center justify-center rounded-field border border-primary-ink bg-primary">
		<AppIcon {icon} tint="on-primary" size={20} />
	</span>
{:else}
	<span class="flex size-[var(--space-compact)] shrink-0 items-center justify-center rounded-full bg-selected">
		<AppIcon {icon} tint="primary" size={20} />
	</span>
{/if}
