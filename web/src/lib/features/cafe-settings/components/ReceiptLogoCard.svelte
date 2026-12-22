<script lang="ts">
	import { api } from '$lib/api';
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import defaultLogo from '$lib/assets/logo/receipt-logo-default.png';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$lib/components/card/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import PhotoField from '$lib/components/form/PhotoField.svelte';
	import { actionText } from '$lib/text/actions';
	import { cafeSettingsText as text } from '$lib/text/cafe-settings';
	import type { CafeSettingsState } from '../cafe-settings.svelte';

	let { cafe }: { cafe: CafeSettingsState } = $props();

	let chosen = $state<File | null>(null);
	let preview = $state<string | null>(null);
	let saved = $state<string | null>(null);
	let previewing = $state(false);
	let problem = $state('');
	let confirming = $state(false);
	let previewRequest = 0;

	const settings = $derived(cafe.settings);
	const shown = $derived(preview ?? saved ?? (settings?.has_receipt_logo ? null : defaultLogo));
	const addressLines = $derived((settings?.address ?? '').split('\n').filter((line) => line.trim()));

	// Kunci berupa teks, supaya pengaturan yang dimuat ulang dengan logo yang sama tidak mengunduh logonya lagi.
	const savedLogoKey = $derived(settings?.has_receipt_logo ? `${settings.outlet_id}:${settings.receipt_logo_version}` : null);

	// Logo tersimpan dimuat ulang setiap versinya naik, dan dilepas saat cabang berganti.
	$effect(() => {
		const key = savedLogoKey;
		let url: string | null = null;
		let cancelled = false;
		saved = null;
		if (key !== null) {
			api.cafeSettings
				.receiptLogo()
				.then((blob) => {
					if (cancelled) return;
					url = URL.createObjectURL(blob);
					saved = url;
				})
				.catch((error: unknown) => {
					if (!cancelled) problem = userMessage(error, text.receiptLogoLoadFailed);
				});
		}
		return () => {
			cancelled = true;
			if (url) URL.revokeObjectURL(url);
		};
	});

	// Tanpa dibaca apa pun, efek ini hanya membersihkan pratinjau saat kartu ditutup.
	$effect(() => () => showPreview(null));

	async function pick(file: File): Promise<void> {
		const request = ++previewRequest;
		problem = '';
		previewing = true;
		try {
			const blob = await api.cafeSettings.previewReceiptLogo(file);
			if (request !== previewRequest) return;
			showPreview(URL.createObjectURL(blob));
			chosen = file;
		} catch (error) {
			if (request !== previewRequest) return;
			clear();
			problem = userMessage(error, text.receiptLogoPreviewFailed);
		} finally {
			if (request === previewRequest) previewing = false;
		}
	}

	function showPreview(url: string | null): void {
		if (preview) URL.revokeObjectURL(preview);
		preview = url;
	}

	function clear(): void {
		previewRequest++;
		previewing = false;
		chosen = null;
		showPreview(null);
	}

	async function save(): Promise<void> {
		if (!chosen) return;
		if (await cafe.saveReceiptLogo(chosen)) clear();
	}

	async function useBuiltIn(): Promise<void> {
		if (await cafe.useBuiltInLogo()) {
			confirming = false;
			clear();
		}
	}
</script>

<Card>
	<CardHeader title={text.receiptLogo} description={text.receiptLogoDescription} />
	<div class="mt-4 grid gap-6 laptop:grid-cols-2">
		<div class="flex flex-col gap-4">
			<PhotoField
				label={text.receiptLogoPick}
				current={null}
				alt={text.receiptLogoAlt}
				prompt={previewing ? text.receiptLogoPreviewing : text.receiptLogoDrop}
				hint={text.receiptLogoDropHint}
				disabled={previewing || cafe.busy}
				onpick={(file) => void pick(file)}
				grow
			/>
			{#if problem}<Banner tone="danger" icon="alert-triangle">{problem}</Banner>{/if}
			{#if settings?.has_receipt_logo || preview}<Banner>{text.receiptLogoPrinterHint}</Banner>{/if}
			{#if preview}
				<div class="flex flex-wrap gap-2">
					<Button label={cafe.busy ? actionText.saving : text.saveReceiptLogo} icon="device-floppy" variant="primary" disabled={cafe.busy} onclick={() => void save()} />
					<Button label={actionText.cancel} disabled={cafe.busy} onclick={clear} />
				</div>
			{:else if settings?.has_receipt_logo}
				<div><Button label={text.useBuiltInLogo} icon="restore" variant="tertiary" disabled={cafe.busy} onclick={() => (confirming = true)} /></div>
			{/if}
		</div>

		<section class="flex flex-col gap-2" aria-label={text.receiptLogoPaper}>
			<div class="flex items-center justify-between gap-2">
				<h3 class="text-xs font-semibold text-brand-muted">{text.receiptLogoPaper}</h3>
				{#if preview}
					<Badge tone="warning">{text.receiptLogoStatusDraft}</Badge>
				{:else if settings?.has_receipt_logo}
					<Badge tone="success">{text.receiptLogoStatusCustom}</Badge>
				{:else}
					<Badge>{text.receiptLogoStatusBuiltIn}</Badge>
				{/if}
			</div>
			<div class="flex flex-1 justify-center rounded-lg bg-brand-soft p-6">
				<!-- Kertas 58 mm memuat 384 titik, jadi 1 titik printer = 1 piksel dan logo tampil dengan perbandingan aslinya. -->
				<div class="flex w-full max-w-96 flex-col items-center gap-1 border border-receipt-line bg-receipt-paper px-4 pt-6 pb-4 text-center">
					{#if shown}
						<!-- Tinggi logo mengikuti gambarnya (kelipatan 8 titik, maksimal 200), jadi hanya lebarnya yang tetap. -->
						<img src={shown} alt={text.receiptLogoAlt} width="200" class="h-auto w-50 [image-rendering:pixelated]" />
					{:else}
						<div class="size-50 animate-pulse rounded-sm bg-receipt-line motion-reduce:animate-none" aria-hidden="true"></div>
					{/if}
					<p class="mt-2 text-sm font-semibold text-receipt-ink">{settings?.name || text.receiptLogoOutletFallback}</p>
					{#each addressLines as line, index (index)}<p class="text-xs text-receipt-muted">{line}</p>{/each}
					{#if settings?.phone}<p class="text-xs text-receipt-muted">{settings.phone}</p>{/if}
					<p class="mt-3 w-full border-t border-dashed border-receipt-line pt-2 text-xs text-receipt-muted">{text.receiptLogoOrderLines}</p>
				</div>
			</div>
		</section>
	</div>
</Card>

<ConfirmDialog open={confirming} title={text.useBuiltInLogoTitle} confirmLabel={text.useBuiltInLogoConfirm} busy={cafe.busy} error={cafe.actionError} onconfirm={() => void useBuiltIn()} oncancel={() => (confirming = false)}>
	<p>{text.useBuiltInLogoBody}</p>
</ConfirmDialog>
