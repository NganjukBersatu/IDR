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
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { todayIso } from '$lib/date/range';
	import { formatRupiah, rupiahDigits, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { payablesApi, type FundAccount, type Payable } from '$mgmt/payables/api';
	import { payableText as text } from '$mgmt/text';

	const id = $derived(page.params.id ?? '');
	let payable = $state<Payable | null>(null);
	let funds = $state<FundAccount[]>([]);
	let draft = $state({ paid_on: todayIso(), amount: '', fund_account_id: '', note: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	async function load(): Promise<void> {
		problem = '';
		try {
			[payable, funds] = await Promise.all([payablesApi.get(id), payablesApi.fundAccounts()]);
			draft.amount = rupiahInput(payable.remaining_amount);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!payable) return found;
		const amount = Number(rupiahDigits(draft.amount) || '0');
		if (amount <= 0) found.amount = text.amountRequired;
		else if (amount > Number(payable.remaining_amount)) found.amount = format(text.payAmountTooHigh, { amount: formatRupiah(payable.remaining_amount) });
		if (!draft.fund_account_id) found.fund_account_id = text.chooseAccount;
		if (!draft.paid_on) found.paid_on = text.payDateRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!payable || !errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await payablesApi.pay(payable.id, { ...draft, amount: rupiahDigits(draft.amount), note: draft.note.trim() || null }, idempotencyKey);
			toast.show(text.paySaved, 'ok');
			void goto(`/tagihan/${payable.id}`, { replaceState: true });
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

{#if payable === null && problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if payable === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.payTitle} description={format(text.payHint, { amount: formatRupiah(payable.remaining_amount) })} {busy} onclose={() => void goto(`/tagihan/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<MoneyField label={text.amount} bind:value={draft.amount} error={errors.get('amount')} required />
			<SelectField label={text.paidFrom} bind:value={draft.fund_account_id} options={funds.map((fund) => ({ value: fund.id, label: fund.name }))} error={errors.get('fund_account_id')} required />
			<TextField label={text.paidOn} type="date" bind:value={draft.paid_on} max={todayIso()} error={errors.get('paid_on')} required />
			<FormWide><TextField label={text.note} bind:value={draft.note} hint={text.noteHint} error={errors.get('note')} maxlength={200} /></FormWide>
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.paySave} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/tagihan/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
