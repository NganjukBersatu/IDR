<script lang="ts">
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import FixButton from '$mgmt/detail-list/FixButton.svelte';

	/** Teks halaman detail catatan keuangan: salah catat dibatalkan, atau diperbaiki lewat form yang menggantikannya. */
	export type VoidTexts = { details: string; voided: string; void: string; confirmTitle: string; confirmBody: string; confirm: string; done: string; retry: string; backToList: string };

	let {
		title,
		backHref,
		details,
		loaded,
		voided,
		canVoid,
		problem,
		texts,
		onretry,
		onvoid,
		fix
	}: {
		title: string;
		backHref: string;
		details: Detail[];
		loaded: boolean;
		voided: boolean;
		canVoid: boolean;
		problem: string;
		texts: VoidTexts;
		onretry: () => void;
		onvoid: () => Promise<void>;
		/** Form catat beserta isian catatan ini; diisi bila catatan boleh diperbaiki. */
		fix?: { path: string; id: string; values: Record<string, string> };
	} = $props();

	let asking = $state(false);
	let busy = $state(false);
	let error = $state('');

	async function confirm(): Promise<void> {
		busy = true;
		error = '';
		try {
			await onvoid();
			asking = false;
			toast.show(texts.done, 'ok');
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}
</script>

<PageHeader {title}>
	{#snippet leading()}
		<Button label={texts.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto(backHref)} />
	{/snippet}
	{#snippet actions()}
		{#if loaded && voided}<Badge tone="warning">{texts.voided}</Badge>{/if}
		{#if loaded && !voided && canVoid && fix}<FixButton {...fix} />{/if}
		{#if loaded && !voided && canVoid}<Button label={texts.void} icon="arrow-back-up" variant="tertiary" onclick={() => (asking = true)} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={texts.retry} icon="refresh" onclick={onretry} />{/snippet}</Banner>
	{:else if !loaded}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<CardHeader title={texts.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
	{/if}
</div>

<ConfirmDialog open={asking} title={texts.confirmTitle} confirmLabel={texts.confirm} danger {busy} {error} onconfirm={() => void confirm()} oncancel={() => (asking = false)}>
	<p>{texts.confirmBody}</p>
</ConfirmDialog>
