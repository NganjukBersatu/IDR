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
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { account } from '$mgmt/account.svelte';
	import { employeesApi, type Employee } from '$mgmt/payroll/api';
	import { employeeText as text } from '$mgmt/text';

	const id = $derived(page.params.id ?? '');
	const outlets = $derived(account.me?.outlets ?? []);
	let employee = $state<Employee | null>(null);
	let draft = $state({ name: '', outlet_id: '', joined_on: '', left_on: '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	async function load(): Promise<void> {
		problem = '';
		try {
			const found = await employeesApi.get(id);
			employee = found;
			draft = { name: found.name, outlet_id: found.outlet_id, joined_on: found.joined_on ?? '', left_on: found.left_on ?? '' };
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!employee) return found;
		if (!draft.name.trim()) found.name = text.nameRequired;
		if (draft.left_on && draft.joined_on && draft.left_on < draft.joined_on) found.left_on = text.leftBeforeJoined;
		return found;
	}

	async function save(): Promise<void> {
		if (!employee || !errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await employeesApi.update(employee.id, employee.etag, { name: draft.name.trim(), outlet_id: draft.outlet_id, joined_on: draft.joined_on || null, left_on: draft.left_on || null });
			toast.show(text.saved, 'ok');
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
	<FormPage wide title={text.editTitle} description={employee.name} {busy} onclose={() => void goto(`/penggajian/karyawan/${id}`)}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<FormWide><TextField label={text.name} bind:value={draft.name} error={errors.get('name')} maxlength={120} required /></FormWide>
			<SelectField label={text.branch} bind:value={draft.outlet_id} options={outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))} error={errors.get('outlet_id')} required />
			<TextField label={text.joinedOn} type="date" bind:value={draft.joined_on} error={errors.get('joined_on')} />
			<TextField label={text.leftOn} type="date" bind:value={draft.left_on} hint={text.leftOnHint} error={errors.get('left_on')} />
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.save} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={() => void goto(`/penggajian/karyawan/${id}`)} />
		{/snippet}
	</FormPage>
</FormShell>
{/if}
