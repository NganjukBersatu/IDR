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
	import TextField from '$lib/components/form/TextField.svelte';
	import { expenseCategoryText as text } from '../text';
	import { expenseCategoriesApi, type ExpenseCategory } from './api';

	let { category = null, onsaved, onclose }: { category?: ExpenseCategory | null; onsaved: () => void; onclose: () => void } = $props();

	// Isian hanya diisi sekali dari kategori yang dibuka; perubahan prop sesudahnya tidak menimpa ketikan pengguna.
	const initial = untrack(() => category);
	let name = $state(initial?.name ?? '');
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	function findProblems(): Record<string, string> {
		return name.trim() ? {} : { name: text.nameRequired };
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			if (initial) await expenseCategoriesApi.rename(initial.id, initial.etag, { name: name.trim() });
			else await expenseCategoriesApi.create({ name: name.trim() });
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
<FormPage wide title={initial ? text.editCategory : text.newCategory} {busy} {onclose}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.name} bind:value={name} hint={text.nameHint} error={errors.get('name')} maxlength={120} required /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
