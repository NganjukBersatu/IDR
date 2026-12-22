<script lang="ts">
	import AppIcon from '$lib/components/icon/AppIcon.svelte';
	import type { IconName } from '$lib/theme/icons';
	import type { BadgeTone } from './types';

	/** Lencana keadaan; ikon bawaan per nada supaya keadaan tidak dibedakan oleh warna saja, dan [icon] menggantinya. */
	let { text, tone, icon }: { text: string; tone: BadgeTone; icon?: IconName } = $props();

	const looks: Record<BadgeTone, string> = {
		positive: 'bg-success-container text-success',
		warning: 'bg-warning-container text-warning',
		danger: 'bg-danger-container text-on-danger-container',
		neutral: 'bg-divider text-content-muted',
		accent: 'bg-accent text-on-accent',
		strong: 'bg-primary text-on-primary'
	};
	const toneIcons: Partial<Record<BadgeTone, IconName>> = { positive: 'Check', warning: 'Alert', danger: 'Close' };
	const shownIcon = $derived(icon ?? toneIcons[tone]);
</script>

<span class="text-label inline-flex items-center gap-1 rounded-full px-3 py-1 {looks[tone]}">{#if shownIcon}<AppIcon icon={shownIcon} tint={null} size={16} />{/if}{text}</span>
