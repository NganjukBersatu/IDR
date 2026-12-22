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
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { loansApi } from '$mgmt/loans/api';
	import { page } from '$app/state';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { correctionText, loanText as text } from '$mgmt/text';

	// Nilai pilihan "Masuk ke" untuk pinjaman yang sudah ada sebelum Saldo Awal.
	const OPENING = 'opening';

	const outlets = $derived(account.me?.outlets ?? []);
	let funds = $state<CashAccount[]>([]);
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	let draft = $state({
		outlet_id: saved.outlet_id ?? ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''),
		lender: saved.lender ?? '',
		principal: saved.principal ?? '',
		received_on: saved.received_on ?? todayIso(),
		due_on: saved.due_on ?? '',
		into: saved.into ?? '',
		description: saved.description ?? ''
	});
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!draft.outlet_id) found.outlet_id = text.chooseBranch;
		if (!draft.lender.trim()) found.lender = text.lenderRequired;
		if (Number(rupiahDigits(draft.principal) || '0') <= 0) found.principal = text.principalRequired;
		if (!draft.received_on) found.received_on = text.dateRequired;
		if (draft.due_on && draft.received_on && draft.due_on < draft.received_on) found.due_on = text.dueBeforeReceived;
		if (!draft.into) found.cash_account_id = text.chooseAccount;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			const loan = await loansApi.create(
				{
					outlet_id: draft.outlet_id,
					lender: draft.lender.trim(),
					principal: rupiahDigits(draft.principal),
					received_on: draft.received_on,
					due_on: draft.due_on || null,
					cash_account_id: draft.into === OPENING ? null : draft.into,
					description: draft.description.trim(),
					replaces_id: replacesId
				},
				idempotencyKey
			);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			await goto(`/pinjaman/${loan.id}`, { replaceState: true });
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
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/pinjaman')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	{#if replacesId}<div class="pb-4"><Banner tone="info" icon="info-circle">{correctionText.notice}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.lender} bind:value={draft.lender} hint={text.lenderHint} error={errors.get('lender')} maxlength={120} required /></FormWide>
		<SelectField label={text.branch} bind:value={draft.outlet_id} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
		<MoneyField label={text.principal} bind:value={draft.principal} error={errors.get('principal')} required />
		<TextField label={text.receivedOn} type="date" bind:value={draft.received_on} max={todayIso()} error={errors.get('received_on')} required />
		<SelectField label={text.receivedInto} bind:value={draft.into} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name })), { value: OPENING, label: text.openingBalance }]} hint={text.receivedIntoHint} error={errors.get('cash_account_id')} required />
		<TextField label={text.dueOn} type="date" bind:value={draft.due_on} hint={text.dueOnHint} error={errors.get('due_on')} />
		<FormWide><TextField label={text.memo} bind:value={draft.description} hint={text.memoHint} error={errors.get('description')} maxlength={200} /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/pinjaman')} />
	{/snippet}
</FormPage>
</FormShell>
