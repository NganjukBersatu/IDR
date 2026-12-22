<script lang="ts">
	import { api } from '$lib/api';
	import { userMessage } from '$lib/api/user-message';
	import type { CashierPrintCategories, MenuCategoryRecord } from '$lib/api/types';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import { whenChanged } from '$lib/stores/when-changed.svelte';
	import { deviceText } from '$lib/text/devices';
	import { format } from '$lib/text/format';

	/** Pemetaan kategori menu ke tiket Bar atau Dapur Mode Kasir untuk satu cabang. */
	let { outletId }: { outletId: string } = $props();

	type Side = 'none' | 'bar' | 'kitchen';
	const OPTIONS: { value: Side; label: string }[] = [
		{ value: 'none', label: deviceText.cashierCategoryNone },
		{ value: 'bar', label: deviceText.cashierCategoryBar },
		{ value: 'kitchen', label: deviceText.cashierCategoryKitchen }
	];

	let categories = $state<MenuCategoryRecord[] | null>(null);
	let sides = $state<Record<string, string>>({});
	let loadError = $state('');
	let saveError = $state('');
	let busy = $state(false);

	function sideOf(mapping: CashierPrintCategories, id: string): Side {
		if (mapping.bar.includes(id)) return 'bar';
		return mapping.kitchen.includes(id) ? 'kitchen' : 'none';
	}

	async function load(): Promise<void> {
		categories = null;
		loadError = '';
		saveError = '';
		try {
			const [records, mapping] = await Promise.all([api.menuCategories.list(), api.devices.cashierCategories(outletId)]);
			sides = Object.fromEntries(records.map((record) => [record.id, sideOf(mapping, record.id)]));
			categories = records;
		} catch (failure) {
			loadError = userMessage(failure, deviceText.cashierCategoriesLoadFailed);
		}
	}

	// Cabang berganti berarti pemetaannya dimuat ulang.
	whenChanged(
		() => outletId,
		() => void load()
	);

	async function save(): Promise<void> {
		if (!categories || busy) return;
		busy = true;
		saveError = '';
		const ids = categories.map((record) => record.id);
		try {
			await api.devices.saveCashierCategories(outletId, {
				bar: ids.filter((id) => sides[id] === 'bar'),
				kitchen: ids.filter((id) => sides[id] === 'kitchen')
			});
			toast.show(deviceText.cashierCategoriesSaved);
		} catch (failure) {
			saveError = userMessage(failure, deviceText.cashierCategoriesSaveFailed);
		} finally {
			busy = false;
		}
	}
</script>

<Card>
	<CardHeader title={deviceText.cashierCategoriesTitle} description={deviceText.cashierCategoriesDescription} />
	{#if loadError}
		<Notice text={loadError} />
	{:else if categories === null}
		<Notice text={deviceText.cashierCategoriesLoading} loading />
	{:else if categories.length === 0}
		<Notice text={deviceText.cashierCategoriesEmpty} />
	{:else}
		<div class="grid gap-3 tablet:grid-cols-2">
			{#each categories as category (category.id)}
				<SelectField label={format(deviceText.cashierCategoryField, { name: category.name })} bind:value={sides[category.id]} options={OPTIONS} />
			{/each}
		</div>
		{#if saveError}<p class="mt-2 text-xs text-danger-700" role="alert">{saveError}</p>{/if}
		<div class="mt-4"><SaveButton busy={busy} onclick={() => void save()} /></div>
	{/if}
</Card>
