<script lang="ts">
	import { goto } from '$app/navigation';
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
	import TextField from '$lib/components/form/TextField.svelte';
	import { ledgerApi } from '$mgmt/ledger/api';
	import { ledgerText as text } from '$mgmt/text';

	let name = $state('');
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	function findProblems(): Record<string, string> {
		return name.trim() ? {} : { name: text.accountNameRequired };
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			await ledgerApi.addCashAccount(name.trim());
			toast.show(text.accountSaved, 'ok');
			void goto('/pembukuan/metode-bayar', { replaceState: true });
		} catch (error) {
			problem = userMessage(error);
		} finally {
			busy = false;
		}
	}
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.newCashAccountTitle} {busy} onclose={() => void goto('/pembukuan/metode-bayar')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.cashAccountName} bind:value={name} hint={text.cashAccountHint} maxlength={120} required error={errors.get('name')} /></FormWide>
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.create} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/pembukuan/metode-bayar')} />
	{/snippet}
</FormPage>
</FormShell>
