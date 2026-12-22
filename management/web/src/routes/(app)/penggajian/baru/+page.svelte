<script lang="ts">
	import { goto } from '$app/navigation';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { shiftDays, todayIso } from '$lib/date/range';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { payrollRunsApi, type RunSummary } from '$mgmt/payroll/api';
	import { payrollText as text } from '$mgmt/text';

	const MAX_PERIOD_DAYS = 62;

	const outlets = $derived(account.me?.outlets ?? []);
	let runs = $state<RunSummary[]>([]);
	let draft = $state({ outlet_id: ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''), period_start: '', period_end: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	/** Usulan periode: bulan sesudah perhitungan terakhir cabang itu, atau bulan lalu bila belum ada. */
	function suggestedPeriod(outletId: string): { period_start: string; period_end: string } {
		const last = runs.find((row) => row.outlet_id === outletId && row.status !== 'voided');
		const start = last ? shiftDays(last.period_end, 1) : `${shiftDays(`${todayIso().slice(0, 8)}01`, -1).slice(0, 8)}01`;
		const nextMonth = new Date(`${start.slice(0, 8)}01T00:00:00Z`);
		nextMonth.setUTCMonth(nextMonth.getUTCMonth() + 1);
		return { period_start: start, period_end: shiftDays(nextMonth.toISOString().slice(0, 10), -1) };
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!draft.outlet_id) found.outlet_id = text.chooseBranch;
		if (!draft.period_start) found.period_start = text.dateRequired;
		if (!draft.period_end) found.period_end = text.dateRequired;
		else if (draft.period_start && (draft.period_end < draft.period_start || draft.period_end >= shiftDays(draft.period_start, MAX_PERIOD_DAYS))) found.period_end = text.periodInvalid;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			const run = await payrollRunsApi.create(draft);
			await goto(`/penggajian/${run.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		payrollRunsApi
			.list(null, null)
			.then((page) => {
				runs = page.runs;
				if (draft.outlet_id && !draft.period_start) draft = { ...draft, ...suggestedPeriod(draft.outlet_id) };
			})
			.catch((error: unknown) => (problem = userMessage(error)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.newRun} description={text.newRunDescription} {busy} onclose={() => void goto('/penggajian')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<SelectField
			label={text.branch}
			bind:value={draft.outlet_id}
			options={outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))}
			error={errors.get('outlet_id')}
			required
			onchange={() => {
				if (draft.outlet_id) draft = { ...draft, ...suggestedPeriod(draft.outlet_id) };
			}}
		/>
		<TextField label={text.periodStart} type="date" bind:value={draft.period_start} error={errors.get('period_start')} required />
		<TextField label={text.periodEnd} type="date" bind:value={draft.period_end} hint={text.periodHint} error={errors.get('period_end')} required />
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.calculate} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/penggajian')} />
	{/snippet}
</FormPage>
</FormShell>
