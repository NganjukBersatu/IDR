<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { todayIso } from '$lib/date/range';
	import { rupiahDigits } from '$lib/format/currency';
	import { fixedAssetsApi, type FixedAsset } from '$mgmt/fixed-assets/api';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { assetText as text } from '$mgmt/text';

	const id = $derived(page.params.id ?? '');
	let asset = $state<FixedAsset | null>(null);
	let funds = $state<CashAccount[]>([]);
	let draft = $state({ disposed_on: todayIso(), proceeds: '', cash_account_id: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	async function load(): Promise<void> {
		problem = '';
		try {
			[asset, funds] = await Promise.all([fixedAssetsApi.get(id), ledgerApi.cashAccounts()]);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const proceeds = Number(rupiahDigits(draft.proceeds) || '0');
		const found: Record<string, string> = {};
		if (!asset) return found;
		if (!draft.disposed_on) found.disposed_on = text.dateRequired;
		else if (draft.disposed_on < asset.in_service_on || draft.disposed_on > todayIso()) found.disposed_on = text.disposeDateInvalid;
		if (proceeds > 0 && !draft.cash_account_id) found.cash_account_id = text.chooseAccount;
		return found;
	}

	async function save(): Promise<void> {
		if (!asset || !errors.submit()) return;
		const proceeds = Number(rupiahDigits(draft.proceeds) || '0');
		busy = true;
		problem = '';
		try {
			await fixedAssetsApi.dispose(asset.id, asset.etag, { disposed_on: draft.disposed_on, proceeds: String(proceeds), cash_account_id: proceeds > 0 ? draft.cash_account_id : null });
			toast.show(text.disposed, 'ok');
			void goto(`/aset/${asset.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void load();
	});
</script>

{#if asset === null && problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if asset === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.disposeTitle} description={asset.name} {busy} onclose={() => void goto(`/aset/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<p class="text-base">{text.disposeHint}</p>
			<TextField label={text.disposedOn} type="date" bind:value={draft.disposed_on} max={todayIso()} error={errors.get('disposed_on')} required />
			<MoneyField label={text.proceeds} bind:value={draft.proceeds} hint={text.proceedsHint} error={errors.get('proceeds')} />
			{#if Number(rupiahDigits(draft.proceeds) || '0') > 0}
				<SelectField label={text.receivedInto} bind:value={draft.cash_account_id} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name }))]} error={errors.get('cash_account_id')} required />
			{/if}
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.disposeSave} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/aset/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
