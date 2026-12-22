<script lang="ts">
	import { goto } from '$app/navigation';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import { account } from '$mgmt/account.svelte';
	import SyncButton from '$mgmt/store-sync/SyncButton.svelte';
	import { syncStatus } from '$mgmt/store-sync/sync-status';
	import { syncStores } from '$mgmt/store-sync/sync-stores';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import { managementApi, type LinkedStore } from '$mgmt/api';
	import { businessText as text, listColumns } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let name = $state(account.business?.name ?? '');
	let nameError = $state('');
	let saving = $state(false);
	let stores = $state<LinkedStore[]>([]);
	let problem = $state('');
	let loaded = $state(false);
	let adding = $state(false);
	let choices = $state<{ store: string; name: string }[] | null>(null);
	let linking = $state('');
	let addProblem = $state('');

	const needsSetup = $derived(stores.filter((item) => syncStatus(item).needsSetup));

	const storeColumns = [
		{ key: 'store', label: listColumns.store, value: (store: LinkedStore) => store.name },
		{ key: 'status', label: text.status, value: (store: LinkedStore) => (store.linked ? text.linkedStatus : text.unlinkedStatus) },
		{
			key: 'sync',
			label: listColumns.sync,
			align: 'left' as const,
			value: (store: LinkedStore) => (store.linked ? syncStatus(store).text : ''),
			class: (store: LinkedStore) => (store.linked && syncStatus(store).danger ? 'text-danger-700' : '')
		}
	];

	async function load(): Promise<void> {
		problem = '';
		try {
			stores = await managementApi.linkedStores();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		} finally {
			loaded = true;
		}
	}

	async function save(): Promise<void> {
		nameError = name.trim() ? '' : text.nameRequired;
		if (nameError) return;
		saving = true;
		try {
			await managementApi.renameBusiness(name.trim());
			await account.load();
			toast.show(text.saved, 'ok');
		} catch (error) {
			nameError = userMessage(error);
		} finally {
			saving = false;
		}
	}

	async function openAdd(): Promise<void> {
		choices = null;
		addProblem = '';
		adding = true;
		try {
			choices = await managementApi.availableStores();
		} catch (error) {
			addProblem = userMessage(error);
		}
	}

	/** Sesudah tertaut, datanya langsung diambil; bila gagal, tokonya tetap tertaut dan bisa disinkronkan ulang. */
	async function link(posStore: string): Promise<void> {
		addProblem = '';
		linking = posStore;
		try {
			const added = await managementApi.addStore(posStore);
			adding = false;
			try {
				await syncStores([added.id]);
				toast.show(text.addStoreDone, 'ok');
			} catch (error) {
				toast.show(userMessage(error), 'error');
			}
			await Promise.all([load(), account.load()]);
		} catch (error) {
			addProblem = userMessage(error);
		} finally {
			linking = '';
		}
	}

	$effect(() => {
		void load();
	});

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load()));
</script>

<PageHeader title={text.title} description={text.description} />

<div class="mt-6 flex flex-col gap-6">
	<Card>
		<CardHeader title={text.identity} />
		<div class="mt-4 flex flex-col gap-4">
			<TextField label={text.name} bind:value={name} maxlength={120} required error={nameError} />
			<div><Button label={text.save} icon="device-floppy" variant="primary" loading={saving} onclick={() => void save()} /></div>
		</div>
	</Card>
	<Card>
		<CardHeader title={text.stores} description={loaded && stores.length === 0 ? text.noStoresBody : text.storesDescription}>
			{#snippet actions()}
				<div class="flex flex-wrap gap-2">
					{#if needsSetup.length > 0}<SyncButton linkIds={needsSetup.map((item) => item.id)} onsynced={() => void load()} />{/if}
					<Button label={text.addStore} icon="plus" variant="secondary" onclick={openAdd} />
				</div>
			{/snippet}
		</CardHeader>
		{#if problem}
			<div class="mt-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>
		{:else if !loaded || stores.length > 0}
			<div class="mt-4">
				<DataTable unit="toko" columns={storeColumns} rows={stores} rowKey={(store) => store.id} onopen={(store) => void goto(`/usaha/toko/${store.id}`)} />
			</div>
		{/if}
	</Card>
	<Card>
		<CardHeader title={text.howTitle} />
		<ol class="mt-4 flex list-decimal flex-col gap-2 pl-5 text-base">
			{#each text.how as step (step.title)}
				<li><span class="font-semibold">{step.title}.</span> <span class="text-brand-muted">{step.body}</span></li>
			{/each}
		</ol>
	</Card>
</div>

<Modal open={adding} title={text.addStoreTitle} description={text.addStoreHint} size="sm" busy={linking !== ''} onclose={() => (adding = false)}>
	<div aria-live="polite" class="flex flex-col gap-3">
		{#if addProblem}
			<Banner tone="danger" icon="alert-triangle">{addProblem}</Banner>
		{:else if choices === null}
			<SkeletonList rows={2} />
		{:else if choices.length === 0}
			<p class="text-base text-brand-muted">{text.noStoreToAdd}</p>
		{:else}
			{#each choices as choice (choice.store)}
				<div class="flex items-center justify-between gap-3">
					<span class="min-w-0 text-base">{choice.name}</span>
					<Button label={text.addStoreConfirm} icon="link" variant="primary" loading={linking === choice.store} disabled={linking !== ''} onclick={() => void link(choice.store)} />
				</div>
			{/each}
		{/if}
	</div>
</Modal>
