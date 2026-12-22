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
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { otherReceiptsApi, type ReceiptChoices } from '$mgmt/other-receipts/api';
	import { page } from '$app/state';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { correctionText, otherReceiptText as text } from '$mgmt/text';

	const outlets = $derived(account.me?.outlets ?? []);
	let choices = $state<ReceiptChoices>({ cash_accounts: [], income_accounts: [] });
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	let outletId = $state(saved.outletId ?? ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''));
	let receivedOn = $state(saved.receivedOn ?? todayIso());
	let description = $state(saved.description ?? '');
	let incomeAccountId = $state(saved.incomeAccountId ?? '');
	let cashAccountId = $state(saved.cashAccountId ?? '');
	let amount = $state(saved.amount ?? '');
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	// Usulan hanya mengisi jenis pendapatan yang belum dipilih; kegagalannya tidak mengganggu pengisian.
	async function suggestIncome(): Promise<void> {
		const memo = description.trim();
		if (!memo || incomeAccountId) return;
		try {
			const found = await otherReceiptsApi.suggestion(memo);
			if (found.income_account_id && !incomeAccountId) incomeAccountId = found.income_account_id;
		} catch {
			// Pengguna tetap bisa memilih sendiri.
		}
	}

	function findProblems(): Record<string, string> {
		const digits = Number(rupiahDigits(amount) || '0');
		const found: Record<string, string> = {};
		if (!outletId) found.outlet_id = text.chooseBranch;
		if (!cashAccountId) found.cash_account_id = text.chooseCashAccount;
		if (!incomeAccountId) found.income_account_id = text.chooseIncomeAccount;
		if (!receivedOn) found.received_on = text.dateRequired;
		if (digits <= 0) found.amount = text.amountRequired;
		if (!description.trim()) found.description = text.memoRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		const digits = Number(rupiahDigits(amount) || '0');
		busy = true;
		problem = '';
		try {
			await otherReceiptsApi.create({ outlet_id: outletId, cash_account_id: cashAccountId, income_account_id: incomeAccountId, received_on: receivedOn, amount: String(digits), description: description.trim(), replaces_id: replacesId }, idempotencyKey);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			void goto('/penerimaan-lain', { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		otherReceiptsApi
			.choices()
			.then((options) => (choices = options))
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/penerimaan-lain')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	{#if replacesId}<div class="pb-4"><Banner tone="info" icon="info-circle">{correctionText.notice}</Banner></div>{/if}
	<FormFields>
		<TextField label={text.date} type="date" bind:value={receivedOn} max={todayIso()} error={errors.get('received_on')} required />
		<SelectField label={text.branch} bind:value={outletId} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
		<FormWide><TextField label={text.memo} bind:value={description} hint={text.memoHint} error={errors.get('description')} maxlength={200} onblur={() => void suggestIncome()} required /></FormWide>
		<SelectField label={text.incomeAccount} bind:value={incomeAccountId} options={[{ value: '', label: text.chooseIncomeAccount }, ...choices.income_accounts.map((item) => ({ value: item.id, label: item.name }))]} hint={text.incomeAccountHint} error={errors.get('income_account_id')} required />
		<SelectField label={text.cashAccount} bind:value={cashAccountId} options={[{ value: '', label: text.chooseCashAccount }, ...choices.cash_accounts.map((item) => ({ value: item.id, label: item.name }))]} error={errors.get('cash_account_id')} required />
		<MoneyField label={text.amount} bind:value={amount} error={errors.get('amount')} required />
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/penerimaan-lain')} />
	{/snippet}
</FormPage>
</FormShell>
