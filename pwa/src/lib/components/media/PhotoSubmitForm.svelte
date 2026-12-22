<script lang="ts">
	import type { Snippet } from 'svelte';
	import PrimaryButton from '$lib/components/button/PrimaryButton.svelte';
	import InlineMessage from '$lib/components/feedback/InlineMessage.svelte';
	import type { PickedPhoto } from '$lib/platform/photo';
	import { t } from '$lib/text/t';
	import PhotoField from './PhotoField.svelte';

	/** Formulir pengiriman berfoto yang seragam; [allowGallery] false memaksa foto dari kamera. Tombol hanya nonaktif saat mengirim; isian yang kurang dijelaskan lewat pesan. */
	let {
		submitLabel,
		onSubmit,
		submitting = false,
		invalidReason = null,
		photoRequired = true,
		allowGallery = true,
		error = null,
		fields
	}: {
		submitLabel: string;
		onSubmit: (photo: Blob | null) => void;
		submitting?: boolean;
		invalidReason?: string | null;
		photoRequired?: boolean;
		allowGallery?: boolean;
		error?: string | null;
		fields?: Snippet;
	} = $props();

	let photo = $state<PickedPhoto | null>(null);
	let attempted = $state(false);

	// Isian pemanggil ada di atas foto, jadi alasannya disebut lebih dulu.
	const missing = $derived(invalidReason ?? (photoRequired && photo === null ? t('media_photo_required') : null));
	const shownError = $derived(attempted && missing !== null ? missing : error);

	function submit(): void {
		if (missing !== null) {
			attempted = true;
			return;
		}
		onSubmit(photo?.blob ?? null);
	}
</script>

<div class="flex w-full flex-col gap-3">
	{@render fields?.()}
	<PhotoField {photo} onPicked={(picked) => (photo = picked)} enabled={!submitting} {allowGallery} />
	{#if shownError}<InlineMessage text={shownError} />{/if}
	<PrimaryButton
		text={submitLabel}
		onclick={submit}
		enabled={!submitting}
		loading={submitting}
	/>
</div>
