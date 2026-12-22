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
	import TextArea from '$lib/components/form/TextArea.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { account } from '../account.svelte';
	import { supplierText as text } from '../text';
	import { suppliersApi, type Supplier } from './api';

	let { supplier = null, onsaved, onclose }: { supplier?: Supplier | null; onsaved: () => void; onclose: () => void } = $props();

	// Isian hanya diisi sekali dari pemasok yang dibuka; perubahan prop sesudahnya tidak menimpa ketikan pengguna.
	const initial = untrack(() => supplier);
	const outlets = $derived(account.me?.outlets ?? []);
	let draft = $state({ name: initial?.name ?? '', outlet_id: initial?.outlet_id ?? '', phone: initial?.phone ?? '', note: initial?.note ?? '' });
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	function findProblems(): Record<string, string> {
		return draft.name.trim() ? {} : { name: text.nameRequired };
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		const body = { name: draft.name.trim(), outlet_id: draft.outlet_id || null, phone: draft.phone.trim() || null, note: draft.note.trim() || null };
		try {
			if (initial) await suppliersApi.update(initial.id, initial.etag, body);
			else await suppliersApi.create(body);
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
<FormPage wide title={initial ? text.editSupplier : text.newSupplier} {busy} {onclose}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.name} bind:value={draft.name} hint={text.nameHint} error={errors.get('name')} maxlength={120} required /></FormWide>
		<SelectField label={text.branch} bind:value={draft.outlet_id} options={[{ value: '', label: text.allBranches }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} hint={text.branchHint} error={errors.get('outlet_id')} />
		<TextField label={text.phone} type="tel" bind:value={draft.phone} hint={text.phoneHint} error={errors.get('phone')} maxlength={30} />
		<FormWide><TextArea label={text.note} bind:value={draft.note} hint={text.noteHint} error={errors.get('note')} maxlength={500} rows={3} /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
