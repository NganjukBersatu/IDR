<script lang="ts">
	import { onMount } from 'svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Banner from '$lib/components/card/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import type { ColorMode } from '$lib/brand/color-mode';
	import type { ProfileState } from '../profile.svelte';
	import { profileText } from '$lib/text/profile';

	let { profile }: { profile: ProfileState } = $props();

	const MODES: readonly { mode: ColorMode; label: string; icon: string }[] = [
		{ mode: 'light', label: profileText.modeLight, icon: 'sun' },
		{ mode: 'dark', label: profileText.modeDark, icon: 'moon' }
	];

	// Toko tanpa palet gelap tidak menampilkan pilihan ini; tandanya dipasang server di <html>.
	let available = $state(false);
	let problem = $state('');

	onMount(() => {
		available = document.documentElement.dataset.darkPalette === 'true';
	});

	async function choose(mode: ColorMode): Promise<void> {
		problem = await profile.setColorMode(mode);
	}
</script>

{#if available}
	<Card>
		<CardHeader title={profileText.appearanceTitle} description={profileText.appearanceDescription} />
		<div class="mt-4 flex flex-wrap gap-2" role="group" aria-label={profileText.appearanceTitle}>
			{#each MODES as item (item.mode)}
				<Button label={item.label} icon={item.icon} active={profile.colorMode === item.mode} disabled={profile.savingMode} onclick={() => void choose(item.mode)} />
			{/each}
		</div>
		{#if problem}<div class="mt-3"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	</Card>
{/if}
