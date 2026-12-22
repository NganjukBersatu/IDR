<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import Badge from '$lib/components/card/Badge.svelte';
	import { formatDateTime } from '$lib/format/datetime';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import SyncButton from '$mgmt/store-sync/SyncButton.svelte';
	import { syncStatus } from '$mgmt/store-sync/sync-status';
	import { syncStores } from '$mgmt/store-sync/sync-stores';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { managementApi, type LinkedStore } from '$mgmt/api';
	import { ledgerApi } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { setupGuideApi, type OutletSteps } from '$mgmt/setup-guide/api';
	import { tour } from '$mgmt/setup-guide/tour.svelte';
	import { businessText as text, listColumns, startGuideText as guide } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let store = $state<LinkedStore | null>(null);
	let chartCount = $state(0);
	let outletSteps = $state<OutletSteps[]>([]);
	let loaded = $state(false);
	let problem = $state('');
	let asking = $state(false);
	let busy = $state(false);
	let error = $state('');
	let removing = $state(false);

	const id = $derived(page.params.id ?? '');
	const syncState = $derived(store ? syncStatus(store) : null);
	const details = $derived.by((): Detail[] => {
		if (!store) return [];
		return [
			{ label: listColumns.store, value: store.name },
			{ label: text.linkedAt, value: formatDateTime(store.linked_at) },
			{ label: text.status, value: store.linked ? text.linkedStatus : text.unlinkedStatus },
			...(syncState && store.linked ? [{ label: text.syncStatus, value: syncState.text, danger: syncState.danger }] : [])
		];
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			const [stores, accounts, steps] = await Promise.all([managementApi.linkedStores(), ledgerApi.accounts(), setupGuideApi.outlets()]);
			outletSteps = steps;
			store = stores.find((item) => item.id === id) ?? null;
			chartCount = accounts.filter((item) => !item.archived).length;
		} catch (failure) {
			problem = userMessage(failure, text.loadFailed);
		} finally {
			loaded = true;
		}
	}

	async function unlink(): Promise<void> {
		busy = true;
		error = '';
		try {
			await managementApi.unlinkStore(id);
			asking = false;
			await load();
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	async function relink(): Promise<void> {
		busy = true;
		try {
			if (!store) return;
			await managementApi.addStore(store.store);
			await syncStores([id]);
			toast.show(text.relinkDone, 'ok');
		} catch (failure) {
			toast.show(userMessage(failure), 'error');
		} finally {
			busy = false;
			await load();
		}
	}

	async function remove(): Promise<void> {
		busy = true;
		error = '';
		try {
			await managementApi.deleteStore(id);
			toast.show(text.removeDone, 'ok');
			void goto('/usaha', { replaceState: true });
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		void load();
	});

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load()));
</script>

<PageHeader title={store?.name ?? text.stores} description={text.storesDescription}>
	{#snippet leading()}
		<Button label={text.back} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/usaha')} />
	{/snippet}
	{#snippet actions()}
		{#if store}
			<div class="flex flex-wrap gap-2">
				{#if store.linked}
					{#if syncState?.needsSetup}<SyncButton linkIds={[store.id]} onsynced={() => void load()} />{/if}
					<Button label={text.unlink} icon="link-off" variant="secondary" onclick={() => ((error = ''), (asking = true))} />
				{:else}
					<Button label={text.relink} icon="link" variant="primary" loading={busy} onclick={() => void relink()} />
					{#if !store.last_success_at}<Button label={text.remove} icon="trash" variant="secondary" onclick={() => ((error = ''), (removing = true))} />{/if}
				{/if}
			</div>
		{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loaded}
		<Card><SkeletonList rows={4} /></Card>
	{:else if !store}
		<Banner tone="info" icon="info-circle">{text.storeNotFound}</Banner>
	{:else}
		<Card><DetailList {details} /></Card>
		{#if store.linked}
		<Card>
			<CardHeader title={text.chartStep} description={format(text.chartStepBody, { count: String(chartCount) })} />
			<div class="mt-4"><Button label={text.chartStepAction} icon="list-details" variant="secondary" href="/pembukuan/akun" /></div>
		</Card>
		<Card>
			<CardHeader title={text.branches} description={text.branchesDescription} />
			{#if store.outlets.length === 0}
				<p class="mt-4 text-base text-brand-muted">{text.noBranches}</p>
			{:else}
				<div class="mt-4 flex flex-col gap-6">
					{#each store.outlets as outlet (outlet.id)}
						<section>
							<h3 class="font-semibold">{outlet.name}</h3>
							<ul class="mt-2 flex flex-col divide-y divide-brand-line">
								{#each guide.branchTasks as task (task.key)}
									{@const status = outletSteps.find((item) => item.outlet_id === outlet.id)?.steps.find((item) => item.key === task.key)}
									<li class="flex flex-wrap items-center justify-between gap-3 py-3">
										<div class="min-w-0 flex-1">
											<p class="flex flex-wrap items-center gap-2 text-base font-semibold">
												{task.title}
												{#if status && task.required}<Badge tone={status.done ? 'success' : 'neutral'}>{status.done ? guide.done : guide.todo}</Badge>{/if}
											</p>
											{#if status}<p class="text-sm text-brand-muted">{format(status.done ? task.doneText : task.todoText, { count: String(status.count) })}</p>{/if}
										</div>
										{#if account.canOpen(task.href)}
										<div class="flex gap-2">
											<Button label={guide.tourShow} variant="primary" small onclick={() => tour.start(task.begin, outlet.id)} />
											<Button label={guide.open} variant="secondary" small onclick={() => (ledgerFilter.outletId = outlet.id)} href={task.href} />
										</div>
										{:else}
											<p class="max-w-sm text-sm text-brand-muted">{guide.needsAccess}</p>
										{/if}
									</li>
								{/each}
							</ul>
						</section>
					{/each}
				</div>
			{/if}
		</Card>
		{/if}
	{/if}
</div>

<ConfirmDialog
	open={asking}
	title={store ? format(text.unlinkTitle, { name: store.name }) : ''}
	confirmLabel={text.unlinkConfirm}
	danger
	typeToConfirm={store?.name}
	{busy}
	{error}
	onconfirm={() => void unlink()}
	oncancel={() => (asking = false)}
>
	<p>{text.unlinkBody}</p>
</ConfirmDialog>

<ConfirmDialog
	open={removing}
	title={store ? format(text.removeTitle, { name: store.name }) : ''}
	confirmLabel={text.removeConfirm}
	danger
	{busy}
	{error}
	onconfirm={() => void remove()}
	oncancel={() => (removing = false)}
>
	<p>{text.removeBody}</p>
</ConfirmDialog>
