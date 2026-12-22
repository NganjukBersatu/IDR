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
	import { rupiahDigits, rupiahInput } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { salesTaxApi } from '$mgmt/sales-tax/api';
	import { taxText as text } from '$mgmt/text';

	const outlets = $derived(account.me?.outlets ?? []);
	let cashAccounts = $state<CashAccount[]>([]);
	let draft = $state({ outlet_id: ledgerFilter.outletId || (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''), cash_account_id: '', paid_on: todayIso(), tax_period: '', amount: '', reference: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!draft.outlet_id) found.outlet_id = text.chooseBranch;
		if (!draft.cash_account_id) found.cash_account_id = text.chooseAccount;
		if (!draft.tax_period) found.tax_period = text.choosePeriod;
		if (!draft.paid_on) found.paid_on = text.dateRequired;
		if (Number(rupiahDigits(draft.amount) || '0') <= 0) found.amount = text.amountRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await salesTaxApi.record({ ...draft, amount: rupiahDigits(draft.amount) }, idempotencyKey);
			toast.show(text.saved, 'ok');
			void goto('/pajak', { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		Promise.all([ledgerApi.cashAccounts(), salesTaxApi.periods(Number(todayIso().slice(0, 4)), ledgerFilter.range.outlet_id)])
			.then(([accounts, year]) => {
				cashAccounts = accounts;
				// Usulan: masa terbaru yang sudah lewat dan masih punya sisa pajak.
				const due = [...year.periods].reverse().find((period) => !period.in_progress && Number(period.tax_unpaid) > 0);
				if (due && !draft.tax_period) draft = { ...draft, tax_period: due.tax_period, amount: rupiahInput(due.tax_unpaid) };
			})
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.recordTitle} description={text.recordHint} {busy} onclose={() => void goto('/pajak')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<SelectField label={text.branch} bind:value={draft.outlet_id} options={outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))} error={errors.get('outlet_id')} required />
		<SelectField label={text.period} bind:value={draft.tax_period} options={[{ value: '', label: text.choosePeriod }, ...ledgerFilter.months.map((month) => ({ value: `${month.value}-01`, label: month.label }))]} error={errors.get('tax_period')} required />
		<MoneyField label={text.amount} bind:value={draft.amount} error={errors.get('amount')} required />
		<SelectField label={text.paidFrom} bind:value={draft.cash_account_id} options={[{ value: '', label: text.chooseAccount }, ...cashAccounts.map((item) => ({ value: item.id, label: item.name }))]} error={errors.get('cash_account_id')} required />
		<TextField label={text.paidOn} type="date" bind:value={draft.paid_on} max={todayIso()} error={errors.get('paid_on')} required />
		<FormWide><TextField label={text.reference} bind:value={draft.reference} hint={text.referenceHint} error={errors.get('reference')} maxlength={120} /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/pajak')} />
	{/snippet}
</FormPage>
</FormShell>
