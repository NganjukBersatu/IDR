<script lang="ts">
	import type { Snippet } from 'svelte';
	import InlineMessage from '$lib/components/feedback/InlineMessage.svelte';
	import PrimaryButton from '$lib/components/button/PrimaryButton.svelte';
	import BottomSheet from './BottomSheet.svelte';

	/**
	 * Lembar formulir seragam: isian dari pemanggil, pesan galat, dan tombol simpan, yang tidak bisa ditutup selama [submitting].
	 * Tombol simpan hanya nonaktif saat mengirim; bila [invalidReason] terisi, menekannya menampilkan alasan itu, bukan mengirim.
	 */
	let {
		title,
		submitLabel,
		onSubmit,
		onDismiss,
		submitting = false,
		invalidReason = null,
		error = null,
		loadingOnSubmit = false,
		children
	}: {
		title: string;
		submitLabel: string;
		onSubmit: () => void;
		onDismiss: () => void;
		submitting?: boolean;
		invalidReason?: string | null;
		error?: string | null;
		loadingOnSubmit?: boolean;
		children: Snippet;
	} = $props();

	let attempted = $state(false);
	const shownError = $derived(attempted && invalidReason !== null ? invalidReason : error);

	function submit(): void {
		if (invalidReason !== null) {
			attempted = true;
			return;
		}
		onSubmit();
	}
</script>

<BottomSheet {title} {onDismiss} dismissible={!submitting}>
	<div class="flex w-full flex-col gap-3">
		{@render children()}
		{#if shownError}<InlineMessage text={shownError} />{/if}
		<PrimaryButton text={submitLabel} onclick={submit} enabled={!submitting} loading={loadingOnSubmit && submitting} />
	</div>
</BottomSheet>
