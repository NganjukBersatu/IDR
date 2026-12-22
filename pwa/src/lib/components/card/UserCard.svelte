<script lang="ts">
	import { dynamicStyle } from '$lib/platform/dynamic-style';
	import AppIcon from '$lib/components/icon/AppIcon.svelte';

	/** Kepala identitas pengguna di puncak dashboard: strip warna bingkai toko yang sudut kanan bawahnya melengkung lebar, sama dengan kepala menu samping web; teks di atasnya gelap dan tebal. */
	let { name, subtitle, photoUrl, tag, padding = '16px' }: { name: string; subtitle?: string | null; photoUrl?: string | null; tag?: string | null; padding?: string } = $props();
</script>

<div class="chrome flex w-full items-center gap-3 rounded-card rounded-br-[2.5rem] bg-primary" use:dynamicStyle={{ padding: padding }}>
	<div class="flex size-[var(--size-avatar-large)] shrink-0 items-center justify-center overflow-hidden rounded-full bg-on-primary-subtle">
		{#if photoUrl}
			<img src={photoUrl} alt="" class="size-full object-cover" />
		{:else}
			<AppIcon icon="UserCircle" tint="on-primary" size={40} />
		{/if}
	</div>
	<div class="min-w-0 flex-1">
		<p class="text-title m-0 break-words text-on-primary">{name}</p>
		{#if subtitle}<p class="text-body m-0 break-words font-semibold text-on-primary">{subtitle}</p>{/if}
		{#if tag}<p class="text-label mt-2 mb-0 inline-block rounded-full bg-on-primary-subtle px-3 py-1 text-on-primary">{tag}</p>{/if}
	</div>
</div>
