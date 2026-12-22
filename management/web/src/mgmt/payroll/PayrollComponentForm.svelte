<script lang="ts">
	import { untrack } from 'svelte';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { amountTypeText, componentKindText, componentText as text, deductionAccountText } from '../text';
	import { componentsApi, type AmountType, type ComponentKind, type DeductionAccount, type PayrollComponent } from './api';

	const KINDS: ComponentKind[] = ['allowance', 'deduction'];
	const AMOUNT_TYPES: AmountType[] = ['fixed_amount', 'per_attendance_day', 'percent_of_base'];
	const DEDUCTION_ACCOUNTS: DeductionAccount[] = ['employee_receivables', 'other_income', 'social_security_payable', 'employee_income_tax_payable'];

	let { component = null, onsaved, onclose }: { component?: PayrollComponent | null; onsaved: () => void; onclose: () => void } = $props();

	// Isian hanya diisi sekali dari komponen yang dibuka; perubahan prop sesudahnya tidak menimpa ketikan pengguna.
	const initial = untrack(() => component);
	let draft = $state({
		name: initial?.name ?? '',
		kind: (initial?.kind ?? 'allowance') as ComponentKind,
		amount_type: (initial?.amount_type ?? 'fixed_amount') as AmountType,
		deduction_account: (initial?.deduction_account ?? '') as DeductionAccount | ''
	});
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!draft.name.trim()) found.name = text.nameRequired;
		if (!initial && draft.kind === 'deduction' && !draft.deduction_account) found.deduction_account = text.chooseDeductionAccount;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			if (initial) await componentsApi.update(initial.id, initial.etag, { name: draft.name.trim() });
			else
				await componentsApi.create({
					name: draft.name.trim(),
					kind: draft.kind,
					amount_type: draft.amount_type,
					deduction_account: draft.kind === 'deduction' && draft.deduction_account ? draft.deduction_account : null
				});
			onsaved();
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={initial ? text.editTitle : text.addTitle} {busy} {onclose}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.name} bind:value={draft.name} hint={text.nameHint} error={errors.get('name')} maxlength={60} required /></FormWide>
		{#if initial}
			<p class="text-sm text-brand-muted">{componentKindText[draft.kind]} · {amountTypeText[draft.amount_type]}. {text.lockedHint}</p>
		{:else}
			<SelectField label={text.kind} bind:value={draft.kind} options={KINDS.map((value) => ({ value, label: componentKindText[value] ?? value }))} error={errors.get('kind')} required />
			<SelectField label={text.amountType} bind:value={draft.amount_type} options={AMOUNT_TYPES.map((value) => ({ value, label: amountTypeText[value] ?? value }))} hint={text.lockedHint} error={errors.get('amount_type')} required />
			{#if draft.kind === 'deduction'}
				<SelectField
					label={text.deductionAccount}
					bind:value={draft.deduction_account}
					options={[{ value: '', label: text.chooseDeductionAccount }, ...DEDUCTION_ACCOUNTS.map((value) => ({ value, label: deductionAccountText[value] ?? value }))]}
					error={errors.get('deduction_account')}
					required
				/>
			{/if}
		{/if}
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
