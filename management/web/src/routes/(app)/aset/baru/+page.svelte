<script lang="ts">
	import { goto } from '$app/navigation';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { todayIso } from '$lib/date/range';
	import { rupiahDigits } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { fixedAssetsApi, type AssetCategory } from '$mgmt/fixed-assets/api';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { page } from '$app/state';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { assetCategoryText, assetText as text, correctionText } from '$mgmt/text';

	// Nilai pilihan "Dibayar dari" untuk aset yang sudah dimiliki sebelum Saldo Awal.
	const OPENING = 'opening';
	const CATEGORIES: AssetCategory[] = ['equipment', 'furniture', 'renovation', 'building', 'vehicle', 'other'];
	const LIFE_PATTERN = /^\d{1,3}$/;

	const outlets = $derived(account.me?.outlets ?? []);
	let funds = $state<CashAccount[]>([]);
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	let draft = $state({
		outlet_id: saved.outlet_id ?? ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''),
		name: saved.name ?? '',
		category: CATEGORIES.find((item) => item === saved.category) ?? 'equipment',
		cost: saved.cost ?? '',
		salvage: saved.salvage ?? '',
		life: saved.life ?? '',
		in_service_on: saved.in_service_on ?? todayIso(),
		from: saved.from ?? '',
		accumulated: saved.accumulated ?? ''
	});
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	function findProblems(): Record<string, string> {
		const cost = Number(rupiahDigits(draft.cost) || '0');
		const salvage = Number(rupiahDigits(draft.salvage) || '0');
		const opening = draft.from === OPENING;
		const accumulated = opening ? Number(rupiahDigits(draft.accumulated) || '0') : 0;
		const life = Number(draft.life);
		const found: Record<string, string> = {};
		if (!draft.outlet_id) found.outlet_id = text.chooseBranch;
		if (!draft.name.trim()) found.name = text.nameRequired;
		if (cost <= 0) found.cost = text.costRequired;
		else if (salvage + accumulated > cost) found.salvage_value = text.salvageTooHigh;
		if (!LIFE_PATTERN.test(draft.life.trim()) || life < 1 || life > 600) found.useful_life_months = text.usefulLifeInvalid;
		if (!draft.in_service_on) found.in_service_on = text.dateRequired;
		if (!draft.from) found.cash_account_id = text.chooseAccount;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		const cost = Number(rupiahDigits(draft.cost) || '0');
		const salvage = Number(rupiahDigits(draft.salvage) || '0');
		const opening = draft.from === OPENING;
		const accumulated = opening ? Number(rupiahDigits(draft.accumulated) || '0') : 0;
		const life = Number(draft.life);
		busy = true;
		problem = '';
		try {
			const asset = await fixedAssetsApi.create(
				{
					outlet_id: draft.outlet_id,
					name: draft.name.trim(),
					category: draft.category,
					cost: String(cost),
					salvage_value: String(salvage),
					useful_life_months: life,
					in_service_on: draft.in_service_on,
					cash_account_id: opening ? null : draft.from,
					accumulated_before: String(accumulated),
					replaces_id: replacesId
				},
				idempotencyKey
			);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			await goto(`/aset/${asset.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		ledgerApi
			.cashAccounts()
			.then((accounts) => (funds = accounts))
			.catch((error: unknown) => (problem = userMessage(error)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/aset')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	{#if replacesId}<div class="pb-4"><Banner tone="info" icon="info-circle">{correctionText.notice}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.name} bind:value={draft.name} hint={text.nameHint} error={errors.get('name')} maxlength={120} required /></FormWide>
		<SelectField label={text.category} bind:value={draft.category} options={CATEGORIES.map((value) => ({ value, label: assetCategoryText[value] ?? value }))} error={errors.get('category')} required />
		<SelectField label={text.branch} bind:value={draft.outlet_id} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
		<SelectField label={text.paidFrom} bind:value={draft.from} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name })), { value: OPENING, label: text.opening }]} hint={text.paidFromHint} error={errors.get('cash_account_id')} required />
		<MoneyField label={text.cost} bind:value={draft.cost} error={errors.get('cost')} required />
		<TextField label={text.usefulLife} bind:value={draft.life} inputmode="numeric" hint={text.usefulLifeHint} error={errors.get('useful_life_months')} maxlength={3} required />
		<TextField label={text.inService} type="date" bind:value={draft.in_service_on} max={todayIso()} error={errors.get('in_service_on')} required />
		<MoneyField label={text.salvage} bind:value={draft.salvage} hint={text.salvageHint} error={errors.get('salvage_value')} />
		{#if draft.from === OPENING}
			<MoneyField label={text.accumulatedBefore} bind:value={draft.accumulated} hint={text.accumulatedBeforeHint} error={errors.get('accumulated_before')} />
		{/if}
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/aset')} />
	{/snippet}
</FormPage>
</FormShell>
