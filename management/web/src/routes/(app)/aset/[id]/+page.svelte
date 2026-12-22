<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { fixedAssetsApi, type FixedAsset } from '$mgmt/fixed-assets/api';
	import { assetStatus } from '$mgmt/fixed-assets/asset-status';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import FixButton from '$mgmt/detail-list/FixButton.svelte';
	import { assetCategoryText, assetText as text } from '$mgmt/text';

	let asset = $state<FixedAsset | null>(null);
	let funds = $state<CashAccount[]>([]);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	let busy = $state(false);
	let voiding = $state(false);
	let voidError = $state('');

	const id = $derived(page.params.id ?? '');
	const canRecord = $derived(account.permissions.has('ledger.record'));
	const open = $derived(asset !== null && !asset.voided && asset.disposed_on === null);
	const fix = $derived(
		asset && {
			path: '/aset/baru',
			id: asset.id,
			values: {
				outlet_id: asset.outlet_id,
				name: asset.name,
				category: asset.category,
				cost: rupiahInput(asset.cost),
				salvage: rupiahInput(asset.salvage_value),
				life: String(asset.useful_life_months),
				in_service_on: asset.in_service_on,
				from: asset.cash_account_id ?? 'opening',
				accumulated: rupiahInput(asset.accumulated_before)
			}
		}
	);
	const fundName = (fundId: string | null): string => funds.find((fund) => fund.id === fundId)?.name ?? '';
	const details = $derived.by((): Detail[] => {
		if (!asset) return [];
		const rows: Detail[] = [
			{ label: text.status, value: assetStatus(asset) },
			{ label: text.category, value: assetCategoryText[asset.category] ?? asset.category },
			{ label: text.branch, value: account.me?.outlets.find((outlet) => outlet.id === asset?.outlet_id)?.name ?? '' },
			{ label: text.inService, value: formatDate(asset.in_service_on) },
			{ label: text.paidFrom, value: asset.acquisition === 'opening' ? text.opening : fundName(asset.cash_account_id) },
			{ label: text.cost, value: formatRupiah(asset.cost) }
		];
		if (Number(asset.salvage_value) > 0) rows.push({ label: text.salvage, value: formatRupiah(asset.salvage_value) });
		rows.push({ label: text.usefulLife, value: format(text.months, { count: String(asset.useful_life_months) }) });
		if (asset.disposed_on) {
			rows.push({ label: text.disposedOn, value: formatDate(asset.disposed_on) }, { label: text.proceeds, value: formatRupiah(asset.disposal_proceeds ?? '0') });
		}
		return rows;
	});
	const depreciation = $derived.by((): Detail[] => {
		if (!asset || asset.voided) return [];
		const rows: Detail[] = [{ label: text.accumulated, value: formatRupiah(asset.accumulated_depreciation) }];
		if (!asset.disposed_on) rows.push({ label: text.monthly, value: formatRupiah(asset.monthly_depreciation) }, { label: text.bookValue, value: formatRupiah(asset.book_value), strong: true });
		return rows;
	});

	async function load(): Promise<void> {
		const mine = ++request;
		problem = '';
		try {
			const [found, accounts] = await Promise.all([fixedAssetsApi.get(id), ledgerApi.cashAccounts()]);
			if (mine !== request) return;
			asset = found;
			funds = accounts;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	async function confirmVoid(): Promise<void> {
		if (!asset) return;
		busy = true;
		voidError = '';
		try {
			asset = await fixedAssetsApi.void(asset.id, asset.etag);
			voiding = false;
			toast.show(text.voided, 'ok');
		} catch (error) {
			voidError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		loading = true;
		void load();
	});
</script>

<PageHeader title={asset?.name ?? text.title}>
	{#snippet leading()}
		<Button label={text.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/aset')} />
	{/snippet}
	{#snippet actions()}
		{#if canRecord && open && fix}<FixButton {...fix} />{/if}
		{#if canRecord && open}<Button label={text.dispose} icon="package-export" href={`/aset/${id}/lepas`} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading || !asset}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<CardHeader title={text.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		{#if depreciation.length > 0}
			<Card>
				<CardHeader title={text.depreciation} />
				<div class="mt-4"><DetailList details={depreciation} /></div>
			</Card>
		{/if}
		{#if canRecord && !asset.voided}
			<div>
				<Button
					label={text.void}
					icon="ban"
					variant="tertiary"
					onclick={() => {
						voiding = true;
						voidError = '';
					}}
				/>
			</div>
		{/if}
	{/if}
</div>

<ConfirmDialog open={voiding} title={text.voidTitle} confirmLabel={text.voidConfirm} {busy} error={voidError} onconfirm={() => void confirmVoid()} oncancel={() => (voiding = false)}>
	{#if asset}<p>{format(text.voidBody, { name: asset.name })}</p>{/if}
</ConfirmDialog>
