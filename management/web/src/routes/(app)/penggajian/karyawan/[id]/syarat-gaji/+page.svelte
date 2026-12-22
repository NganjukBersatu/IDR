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
	import { rupiahDigits, rupiahInput } from '$lib/format/currency';
	import { employeesApi, type Employee, type PayBasis } from '$mgmt/payroll/api';
	import { employeeText as text, payBasisText } from '$mgmt/text';

	const PAY_BASES: PayBasis[] = ['monthly', 'daily', 'hourly'];

	const id = $derived(page.params.id ?? '');
	let employee = $state<Employee | null>(null);
	let draft = $state<{ effective_from: string; pay_basis: PayBasis; base_amount: string; overtime_hourly_amount: string; absence_daily_amount: string }>({ effective_from: todayIso(), pay_basis: 'monthly', base_amount: '', overtime_hourly_amount: '', absence_daily_amount: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	async function load(): Promise<void> {
		problem = '';
		try {
			const found = await employeesApi.get(id);
			employee = found;
			const current = found.current_pay_terms;
			draft = {
				effective_from: todayIso(),
				pay_basis: current?.pay_basis ?? 'monthly',
				base_amount: current ? rupiahInput(current.base_amount) : '',
				overtime_hourly_amount: current?.overtime_hourly_amount ? rupiahInput(current.overtime_hourly_amount) : '',
				absence_daily_amount: current?.absence_daily_amount ? rupiahInput(current.absence_daily_amount) : ''
			};
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!employee) return found;
		if (!draft.effective_from) found.effective_from = text.dateRequired;
		if (Number(rupiahDigits(draft.base_amount) || '0') <= 0) found.base_amount = text.amountRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!employee || !errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await employeesApi.addPayTerms(employee.id, {
				effective_from: draft.effective_from,
				pay_basis: draft.pay_basis,
				base_amount: rupiahDigits(draft.base_amount),
				overtime_hourly_amount: rupiahDigits(draft.overtime_hourly_amount) || null,
				absence_daily_amount: draft.pay_basis === 'monthly' ? rupiahDigits(draft.absence_daily_amount) || null : null
			});
			toast.show(text.payTermsSaved, 'ok');
			void goto(`/penggajian/karyawan/${employee.id}`, { replaceState: true });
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

{#if employee === null && problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if employee === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.payTermsTitle} description={text.payTermsDescription} {busy} onclose={() => void goto(`/penggajian/karyawan/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<TextField label={text.effectiveFrom} type="date" bind:value={draft.effective_from} error={errors.get('effective_from')} required />
			<SelectField label={text.payBasis} bind:value={draft.pay_basis} options={PAY_BASES.map((value) => ({ value, label: payBasisText[value] ?? value }))} error={errors.get('pay_basis')} required />
			<MoneyField label={text.baseAmount} bind:value={draft.base_amount} error={errors.get('base_amount')} required />
			<MoneyField label={text.overtimeHourly} bind:value={draft.overtime_hourly_amount} hint={text.overtimeHourlyHint} error={errors.get('overtime_hourly_amount')} />
			{#if draft.pay_basis === 'monthly'}
				<MoneyField label={text.absenceDaily} bind:value={draft.absence_daily_amount} hint={text.absenceDailyHint} error={errors.get('absence_daily_amount')} />
			{/if}
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.save} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/penggajian/karyawan/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
