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
	import { capitalApi, type MovementKind } from '$mgmt/capital/api';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { page } from '$app/state';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { capitalText as text, correctionText, movementKindText } from '$mgmt/text';

	const KINDS: MovementKind[] = ['deposit', 'drawing'];

	const outlets = $derived(account.me?.outlets ?? []);
	let funds = $state<CashAccount[]>([]);
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	let kind = $state<MovementKind>(saved.kind === 'drawing' ? 'drawing' : 'deposit');
	let outletId = $state(saved.outletId ?? ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''));
	let cashAccountId = $state(saved.cashAccountId ?? '');
	let movedOn = $state(saved.movedOn ?? todayIso());
	let amount = $state(saved.amount ?? '');
	let description = $state(saved.description ?? '');
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	function findProblems(): Record<string, string> {
		const digits = Number(rupiahDigits(amount) || '0');
		const found: Record<string, string> = {};
		if (!outletId) found.outlet_id = text.chooseBranch;
		if (!cashAccountId) found.cash_account_id = text.chooseAccount;
		if (!movedOn) found.moved_on = text.dateRequired;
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
			await capitalApi.create({ kind, outlet_id: outletId, cash_account_id: cashAccountId, moved_on: movedOn, amount: String(digits), description: description.trim(), replaces_id: replacesId }, idempotencyKey);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			void goto('/modal', { replaceState: true });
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
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/modal')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	{#if replacesId}<div class="pb-4"><Banner tone="info" icon="info-circle">{correctionText.notice}</Banner></div>{/if}
	<FormFields>
		<SelectField label={text.kind} bind:value={kind} options={KINDS.map((value) => ({ value, label: movementKindText[value] ?? value }))} error={errors.get('kind')} required />
		<SelectField label={text.branch} bind:value={outletId} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
		<SelectField label={text.account} bind:value={cashAccountId} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name }))]} hint={kind === 'deposit' ? text.accountHintDeposit : text.accountHintDrawing} error={errors.get('cash_account_id')} required />
		<MoneyField label={text.amount} bind:value={amount} error={errors.get('amount')} required />
		<TextField label={text.date} type="date" bind:value={movedOn} max={todayIso()} error={errors.get('moved_on')} required />
		<FormWide><TextField label={text.memo} bind:value={description} hint={text.memoHint} error={errors.get('description')} maxlength={200} required /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/modal')} />
	{/snippet}
</FormPage>
</FormShell>
