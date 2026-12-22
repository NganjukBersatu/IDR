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
	import { formatRupiah, rupiahDigits, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import type { CashAccount } from '$mgmt/ledger/api';
	import { payrollRunsApi, type Run } from '$mgmt/payroll/api';
	import { payrollText as text } from '$mgmt/text';

	const id = $derived(page.params.id ?? '');
	let run = $state<Run | null>(null);
	let funds = $state<CashAccount[]>([]);
	let draft = $state({ paid_on: todayIso(), amount: '', cash_account_id: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();
	const remaining = $derived(run ? Number(run.total_net) - Number(run.paid_amount) : 0);

	async function load(): Promise<void> {
		problem = '';
		try {
			[run, funds] = await Promise.all([payrollRunsApi.get(id), payrollRunsApi.fundAccounts()]);
			draft.amount = rupiahInput(String(Number(run.total_net) - Number(run.paid_amount)));
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!run) return found;
		const amount = Number(rupiahDigits(draft.amount) || '0');
		if (amount <= 0) found.amount = text.amountRequired;
		else if (amount > remaining) found.amount = format(text.amountTooHigh, { amount: formatRupiah(String(remaining)) });
		if (!draft.cash_account_id) found.cash_account_id = text.chooseAccount;
		if (!draft.paid_on) found.paid_on = text.dateRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!run || !errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await payrollRunsApi.pay(run.id, { ...draft, amount: rupiahDigits(draft.amount) }, idempotencyKey);
			toast.show(text.paySaved, 'ok');
			void goto(`/penggajian/${run.id}`, { replaceState: true });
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

{#if run === null && problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if run === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.pay} description={format(text.payHint, { amount: formatRupiah(String(remaining)) })} {busy} onclose={() => void goto(`/penggajian/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<MoneyField label={text.amount} bind:value={draft.amount} error={errors.get('amount')} required />
			<SelectField label={text.paidFrom} bind:value={draft.cash_account_id} options={[{ value: '', label: text.chooseAccount }, ...funds.map((fund) => ({ value: fund.id, label: fund.name }))]} error={errors.get('cash_account_id')} required />
			<TextField label={text.paidOn} type="date" bind:value={draft.paid_on} max={todayIso()} error={errors.get('paid_on')} required />
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.paySave} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/penggajian/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
