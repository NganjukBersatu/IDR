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
	import type { ManagedTexts } from '$mgmt/detail-list/managed-texts';

	let {
		title,
		backHref,
		details,
		loaded,
		archived,
		problem,
		texts,
		editHref,
		onretry,
		onarchive,
		onrestore,
		onremove,
		note
	}: {
		title: string;
		backHref: string;
		details: Detail[];
		loaded: boolean;
		archived: boolean;
		problem: string;
		texts: ManagedTexts;
		/** Kosong bila pengguna tidak berhak atau datanya tidak bisa diubah. */
		editHref?: string;
		onretry: () => void;
		/** Kosong bila pengguna tidak berhak atau datanya tidak bisa diarsipkan. */
		onarchive?: () => Promise<void>;
		onrestore?: () => Promise<void>;
		/** Hapus permanen; kosong bila datanya tidak boleh dihapus. */
		onremove?: () => Promise<void>;
		/** Penjelasan singkat di bawah rincian, misalnya alasan data tidak bisa dihapus. */
		note?: string;
	} = $props();

	let asking = $state(false);
	let removing = $state(false);
	let busy = $state(false);
	let error = $state('');
	let actionProblem = $state('');

	async function archive(): Promise<void> {
		if (!onarchive || !texts.archive) return;
		busy = true;
		error = '';
		try {
			await onarchive();
			asking = false;
			toast.show(texts.archive.done, 'ok');
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	async function remove(): Promise<void> {
		if (!onremove || !texts.remove) return;
		busy = true;
		error = '';
		try {
			await onremove();
			toast.show(texts.remove.done, 'ok');
			void goto(backHref, { replaceState: true });
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	async function restore(): Promise<void> {
		if (!onrestore || !texts.restore) return;
		actionProblem = '';
		try {
			await onrestore();
			toast.show(texts.restore.done, 'ok');
		} catch (failure) {
			actionProblem = userMessage(failure);
		}
	}
</script>

<PageHeader {title}>
	{#snippet leading()}
		<Button label={texts.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto(backHref)} />
	{/snippet}
	{#snippet actions()}
		{#if loaded && archived && texts.archivedBadge}<Badge tone="warning">{texts.archivedBadge}</Badge>{/if}
		{#if loaded && archived && onrestore && texts.restore}<Button label={texts.restore.label} icon="arrow-back-up" variant="primary" onclick={() => void restore()} />{/if}
		{#if loaded && !archived && editHref && texts.edit}<Button label={texts.edit} icon="pencil" href={editHref} />{/if}
		{#if loaded && !archived && onarchive && texts.archive}<Button label={texts.archive.label} icon="archive" variant="tertiary" onclick={() => ((error = ''), (asking = true))} />{/if}
		{#if loaded && onremove && texts.remove}<Button label={texts.remove.label} icon="trash" variant="tertiary" onclick={() => ((error = ''), (removing = true))} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={texts.retry} icon="refresh" onclick={onretry} />{/snippet}</Banner>
	{:else if !loaded}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		{#if actionProblem}<Banner tone="danger" icon="alert-triangle">{actionProblem}</Banner>{/if}
		<Card>
			<CardHeader title={texts.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		{#if note}<Banner tone="info" icon="info-circle">{note}</Banner>{/if}
	{/if}
</div>

{#if texts.archive}
	<ConfirmDialog open={asking} title={texts.archive.title} confirmLabel={texts.archive.confirm} {busy} {error} onconfirm={() => void archive()} oncancel={() => (asking = false)}>
		<p>{texts.archive.body}</p>
	</ConfirmDialog>
{/if}

{#if texts.remove}
	<ConfirmDialog open={removing} title={texts.remove.title} confirmLabel={texts.remove.confirm} {busy} {error} onconfirm={() => void remove()} oncancel={() => (removing = false)}>
		<p>{texts.remove.body}</p>
	</ConfirmDialog>
{/if}
