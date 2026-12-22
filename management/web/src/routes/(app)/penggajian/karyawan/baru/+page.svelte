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
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { todayIso } from '$lib/date/range';
	import { account } from '$mgmt/account.svelte';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { employeesApi, type PosCandidate } from '$mgmt/payroll/api';
	import { employeeText as text } from '$mgmt/text';

	const outlets = $derived(account.me?.outlets ?? []);
	const branchName = (outletId: string): string => outlets.find((outlet) => outlet.id === outletId)?.name ?? '';
	let candidates = $state<PosCandidate[]>([]);
	let draft = $state({ source: 'pos', pos_user_id: '', name: '', outlet_id: ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''), joined_on: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	// Pengguna kasir tingkat toko tidak punya cabang, jadi cabangnya dipilih di sini.
	const needsBranch = $derived(draft.source === 'pos' && candidates.some((candidate) => candidate.pos_user_id === draft.pos_user_id && !candidate.outlet_id));

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (draft.source === 'pos' && !draft.pos_user_id) found.pos_user_id = text.choosePosUser;
		if (needsBranch && !draft.outlet_id) found.outlet_id = text.chooseBranch;
		if (draft.source === 'manual') {
			if (!draft.name.trim()) found.name = text.nameRequired;
			if (!draft.outlet_id) found.outlet_id = text.chooseBranch;
		}
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			const body = draft.source === 'pos' ? { pos_user_id: draft.pos_user_id, ...(needsBranch ? { outlet_id: draft.outlet_id } : {}) } : { name: draft.name.trim(), outlet_id: draft.outlet_id, joined_on: draft.joined_on || null };
			const created = await employeesApi.create(body);
			toast.show(text.added, 'ok');
			await goto(`/penggajian/karyawan/${created.id}`, { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		// shortcut: hanya 100 pengguna kasir pertama yang belum tercatat; tambahkan pencarian bila jumlahnya melewati itu.
		employeesApi
			.candidates(null)
			.then((page) => {
				candidates = page.candidates;
				if (candidates.length === 0) draft.source = 'manual';
			})
			.catch((error: unknown) => (problem = userMessage(error)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/penggajian/karyawan')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<SelectField
			label={text.source}
			bind:value={draft.source}
			options={[
				{ value: 'pos', label: text.fromPos },
				{ value: 'manual', label: text.manual }
			]}
		/>
		{#if draft.source === 'pos'}
			{#if candidates.length === 0}
				<p class="text-base text-brand-muted">{text.noCandidates}</p>
			{:else}
				<SelectField
					label={text.fromPos}
					bind:value={draft.pos_user_id}
					options={[{ value: '', label: text.choosePosUser }, ...candidates.map((candidate) => ({ value: candidate.pos_user_id, label: candidate.outlet_id ? `${candidate.name} · ${branchName(candidate.outlet_id)}` : candidate.name }))]}
					hint={text.fromPosHint}
					error={errors.get('pos_user_id')}
					required
				/>
				{#if needsBranch}
					<SelectField label={text.branch} bind:value={draft.outlet_id} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
				{/if}
			{/if}
		{:else}
			<FormWide><TextField label={text.name} bind:value={draft.name} error={errors.get('name')} maxlength={120} required /></FormWide>
			<SelectField label={text.branch} bind:value={draft.outlet_id} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
			<TextField label={text.joinedOn} type="date" bind:value={draft.joined_on} max={todayIso()} error={errors.get('joined_on')} />
		{/if}
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.add} {busy} disabled={draft.source === 'pos' && candidates.length === 0} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/penggajian/karyawan')} />
	{/snippet}
</FormPage>
</FormShell>
