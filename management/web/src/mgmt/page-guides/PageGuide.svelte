<script lang="ts">
	import { page } from '$app/state';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import TextArea from '$lib/components/form/TextArea.svelte';
	import MarkdownView from '$lib/components/markdown/MarkdownView.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { guideText as text } from '$mgmt/text';
	import { pageGuidesApi, type PageGuide } from './api';
	import { defaultGuide, guideKey } from './default-guides';

	const NOT_FOUND = 404;
	const BODY_MAX = 4000;

	let open = $state(false);
	let loading = $state(false);
	let problem = $state('');
	// null berarti usaha ini belum menyunting panduan halaman ini, jadi yang tampil panduan bawaan.
	let saved = $state<PageGuide | null>(null);
	let editing = $state(false);
	let draft = $state('');
	let draftError = $state('');
	let busy = $state(false);
	let confirmingReset = $state(false);
	let request = 0;

	const key = $derived(guideKey(page.route.id));
	const shown = $derived(saved?.body ?? defaultGuide(key));

	async function load(): Promise<void> {
		const mine = ++request;
		loading = true;
		problem = '';
		try {
			const guide = await pageGuidesApi.get(key);
			if (mine === request) saved = guide;
		} catch (error) {
			if (mine !== request) return;
			if (error instanceof ApiError && error.status === NOT_FOUND) saved = null;
			else problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	function show(): void {
		open = true;
		editing = false;
		void load();
	}

	function edit(): void {
		draft = shown;
		draftError = '';
		problem = '';
		editing = true;
	}

	async function save(): Promise<void> {
		const body = draft.trim();
		if (body === '') {
			draftError = text.bodyRequired;
			return;
		}
		busy = true;
		problem = '';
		try {
			saved = saved ? await pageGuidesApi.update(key, saved.etag, body) : await pageGuidesApi.create(key, body);
			editing = false;
			toast.show(text.saved);
		} catch (error) {
			problem = userMessage(error, text.saveFailed);
		} finally {
			busy = false;
		}
	}

	async function reset(): Promise<void> {
		if (!saved) return;
		busy = true;
		problem = '';
		try {
			await pageGuidesApi.remove(key, saved.etag);
			saved = null;
			editing = false;
			toast.show(text.resetDone);
		} catch (error) {
			problem = userMessage(error, text.saveFailed);
		} finally {
			busy = false;
			confirmingReset = false;
		}
	}
</script>

<Button label={text.open} icon="help-circle" variant="tertiary" compact onclick={show} />

<Modal {open} title={editing ? text.editTitle : text.title} description={editing ? text.editDescription : undefined} {busy} onclose={() => (open = false)}>
	<div class="flex flex-col gap-4">
		{#if problem}
			<Banner tone="danger" icon="alert-triangle">
				{problem}
				{#snippet action()}{#if !editing}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/if}{/snippet}
			</Banner>
		{/if}
		{#if loading}
			<SkeletonList />
		{:else if editing}
			<TextArea label={text.body} bind:value={draft} hint={text.bodyHint} error={draftError} maxlength={BODY_MAX} rows={14} required />
		{:else if !problem}
			<MarkdownView source={shown} />
		{/if}
	</div>
	{#snippet footer()}
		{#if editing}
			<CancelButton disabled={busy} onclick={() => (editing = false)} />
			<SaveButton label={text.save} {busy} onclick={() => void save()} />
		{:else if !loading && !problem}
			{#if saved}<Button label={text.reset} icon="arrow-back-up" variant="tertiary" onclick={() => (confirmingReset = true)} />{/if}
			<Button label={text.edit} icon="pencil" onclick={edit} />
		{/if}
	{/snippet}
</Modal>

<ConfirmDialog open={confirmingReset} title={text.resetTitle} confirmLabel={text.resetConfirm} {busy} onconfirm={() => void reset()} oncancel={() => (confirmingReset = false)}>
	{text.resetBody}
</ConfirmDialog>
