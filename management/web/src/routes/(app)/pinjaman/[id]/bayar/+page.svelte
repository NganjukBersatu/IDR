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
	import { formatRupiah, rupiahDigits } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { loansApi, type Loan } from '$mgmt/loans/api';
	import { loanText as text } from '$mgmt/text';

	const id = $derived(page.params.id ?? '');
	let loan = $state<Loan | null>(null);
	let funds = $state<CashAccount[]>([]);
	let draft = $state({ cash_account_id: '', paid_on: todayIso(), principal: '', interest: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	async function load(): Promise<void> {
		problem = '';
		try {
			[loan, funds] = await Promise.all([loansApi.get(id), ledgerApi.cashAccounts()]);
			if (funds.length === 1) draft.cash_account_id = funds[0]!.id;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const principal = Number(rupiahDigits(draft.principal) || '0');
		const interest = Number(rupiahDigits(draft.interest) || '0');
		const found: Record<string, string> = {};
		if (!loan) return found;
		if (!draft.cash_account_id) found.cash_account_id = text.chooseAccount;
		if (!draft.paid_on) found.paid_on = text.dateRequired;
		if (principal + interest <= 0) found.principal = text.amountRequired;
		else if (principal > Number(loan.remaining)) found.principal = format(text.principalTooHigh, { amount: formatRupiah(loan.remaining) });
		return found;
	}

	async function save(): Promise<void> {
		if (!loan || !errors.submit()) return;
		const principal = Number(rupiahDigits(draft.principal) || '0');
		const interest = Number(rupiahDigits(draft.interest) || '0');
		busy = true;
		problem = '';
		try {
			await loansApi.pay(loan.id, { cash_account_id: draft.cash_account_id, paid_on: draft.paid_on, principal: String(principal), interest: String(interest) }, idempotencyKey);
			toast.show(text.paySaved, 'ok');
			void goto(`/pinjaman/${loan.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

{#if loan === null && problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if loan === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.payTitle} description={format(text.payHint, { amount: formatRupiah(loan.remaining) })} {busy} onclose={() => void goto(`/pinjaman/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<MoneyField label={text.principalPart} bind:value={draft.principal} error={errors.get('principal')} />
			<MoneyField label={text.interest} bind:value={draft.interest} error={errors.get('interest')} />
			<TextField label={text.paidOn} type="date" bind:value={draft.paid_on} max={todayIso()} error={errors.get('paid_on')} required />
			<SelectField label={text.paidFrom} bind:value={draft.cash_account_id} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name }))]} error={errors.get('cash_account_id')} required />
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.paySave} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/pinjaman/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
