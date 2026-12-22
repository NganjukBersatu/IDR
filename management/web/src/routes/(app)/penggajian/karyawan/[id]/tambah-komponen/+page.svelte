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
	import { format } from '$lib/text/format';
	import { componentsApi, employeesApi, type Employee, type PayrollComponent } from '$mgmt/payroll/api';
	import { componentKindText, componentText as text, employeeText } from '$mgmt/text';

	// shortcut: hanya 100 komponen aktif pertama yang bisa dipilih; ganti dengan kotak pilih berpencarian bila jumlahnya melewati itu.
	const COMPONENTS_LIMIT = 100;
	const PERCENT_PATTERN = /^\d{1,3}([.,]\d{1,4})?$/;

	const id = $derived(page.params.id ?? '');
	let employee = $state<Employee | null>(null);
	let components = $state<PayrollComponent[]>([]);
	let draft = $state({ component_id: '', effective_from: todayIso(), effective_until: '', value: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	const chosen = $derived(components.find((component) => component.id === draft.component_id));

	async function load(): Promise<void> {
		problem = '';
		try {
			const [found, active] = await Promise.all([employeesApi.get(id), componentsApi.list(false, null, COMPONENTS_LIMIT)]);
			employee = found;
			components = active.components;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		const percent = chosen?.amount_type === 'percent_of_base';
		const value = draft.value.trim();
		if (!chosen) found.component_id = text.chooseComponent;
		if (!draft.effective_from) found.effective_from = text.dateRequired;
		if (draft.effective_until && draft.effective_until < draft.effective_from) found.effective_until = text.untilBeforeFrom;
		if (percent && (!PERCENT_PATTERN.test(value) || Number(value.replace(',', '.')) <= 0 || Number(value.replace(',', '.')) > 100)) found.value = text.percentInvalid;
		if (chosen && !percent && Number(rupiahDigits(value) || '0') <= 0) found.value = text.amountRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!employee || !errors.submit()) return;
		const percent = chosen?.amount_type === 'percent_of_base';
		const value = draft.value.trim();
		busy = true;
		problem = '';
		try {
			await componentsApi.assign(employee.id, {
				component_id: draft.component_id,
				effective_from: draft.effective_from,
				effective_until: draft.effective_until || null,
				amount: percent ? null : rupiahDigits(value),
				rate_percent: percent ? value.replace(',', '.') : null
			});
			toast.show(text.assignSaved, 'ok');
			void goto(`/penggajian/karyawan/${employee.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (fields.amount || fields.rate_percent) fields.value = fields.amount ?? fields.rate_percent ?? '';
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
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={employeeText.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if employee === null}
	<Card><SkeletonList rows={4} /></Card>
{:else}
<FormShell {busy} onsubmit={() => void save()}>
	<FormPage wide title={text.assignTitle} description={employee.name} {busy} onclose={() => void goto(`/penggajian/karyawan/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<SelectField
				label={text.name}
				bind:value={draft.component_id}
				options={[{ value: '', label: text.chooseComponent }, ...components.map((component) => ({ value: component.id, label: `${component.name} · ${componentKindText[component.kind] ?? ''}` }))]}
				error={errors.get('component_id')}
				required
			/>
			{#if chosen?.amount_type === 'percent_of_base'}
				<TextField label={text.ratePercent} bind:value={draft.value} inputmode="decimal" error={errors.get('value')} maxlength={8} required />
			{:else if chosen}
				<MoneyField label={chosen.amount_type === 'per_attendance_day' ? format(text.perDay, { amount: text.amount }) : text.amount} bind:value={draft.value} error={errors.get('value')} required />
			{/if}
			<TextField label={text.effectiveFrom} type="date" bind:value={draft.effective_from} error={errors.get('effective_from')} required />
			<TextField label={text.effectiveUntil} type="date" bind:value={draft.effective_until} hint={text.effectiveUntilHint} error={errors.get('effective_until')} />
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.assign} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/penggajian/karyawan/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
