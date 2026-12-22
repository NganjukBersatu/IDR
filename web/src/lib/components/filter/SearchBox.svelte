<script lang="ts">
	import { api } from '$lib/api';
	import { onDestroy } from 'svelte';
	import { controlText } from '$lib/text/controls';
	import { format } from '$lib/text/format';

	let {
		value = $bindable(''),
		placeholder = controlText.searchPlaceholder,
		label = controlText.search,
		delay = 250,
		onsearch,
		explain = true,
		class: className = ''
	}: {
		value?: string;
		placeholder?: string;
		label?: string;
		delay?: number;
		onsearch?: (query: string) => void;
		/** Menampilkan ejaan pengganti yang dipakai pencarian. */
		explain?: boolean;
		class?: string;
	} = $props();

	let timer: ReturnType<typeof setTimeout> | undefined;

	function emit(query: string): void {
		clearTimeout(timer);
		if (delay <= 0) {
			onsearch?.(query);
			return;
		}
		timer = setTimeout(() => onsearch?.(query), delay);
	}

	function handleInput(event: Event): void {
		value = (event.currentTarget as HTMLInputElement).value;
		emit(value);
	}

	function clear(): void {
		value = '';
		clearTimeout(timer);
		onsearch?.('');
	}

	let corrected = $state('');
	const EXPLAIN_DELAY_MILLIS = 400;

	$effect(() => {
		const query = value.trim();
		corrected = '';
		if (!explain || !query) return;
		let stale = false;
		const wait = setTimeout(async () => {
			try {
				const answer = await api.search.interpretation(query);
				if (!stale) corrected = answer.corrected ?? '';
			} catch {
				// Keterangan ini pelengkap; hasil pencarian punya pesan gagalnya sendiri.
			}
		}, EXPLAIN_DELAY_MILLIS);
		return () => {
			stale = true;
			clearTimeout(wait);
		};
	});

	onDestroy(() => clearTimeout(timer));
</script>

<div class={className}>
<div class="relative">
	<i class="ti ti-search pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-brand-faint" aria-hidden="true"></i>
	<input
		type="text"
		inputmode="search"
		enterkeyhint="search"
		autocomplete="off"
		{placeholder}
		aria-label={label}
		{value}
		oninput={handleInput}
		class="w-full rounded-md border border-brand-line bg-brand-surface py-2 pl-9 pr-9 text-sm outline-none focus:border-brand"
	/>
	{#if value}
		<button
			type="button"
			onclick={clear}
			aria-label={controlText.clearSearch}
			class="absolute right-1 top-1/2 flex size-7 min-h-0 min-w-0 -translate-y-1/2 items-center justify-center rounded-md text-brand-muted hover:bg-brand-tint hover:text-brand-muted"
		>
			<i class="ti ti-x" aria-hidden="true"></i>
		</button>
	{/if}
</div>
	{#if corrected}
		<p class="mt-1 flex items-start gap-1 text-xs text-brand-muted" role="status"><i class="ti ti-info-circle mt-0.5" aria-hidden="true"></i>{format(controlText.searchCorrected, { text: corrected })}</p>
	{/if}
</div>
