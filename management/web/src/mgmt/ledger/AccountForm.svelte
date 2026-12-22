<script lang="ts">
	import { untrack } from 'svelte';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { format } from '$lib/text/format';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import { accountKindHelp, accountKindText, ledgerText as text } from '../text';
	import { ledgerApi, type AccountChange, type AccountDetail, type AccountKind } from './api';

	let { account = null, onsaved, onclose }: { account?: AccountDetail | null; onsaved: (saved: AccountDetail) => void; onclose: () => void } = $props();

	// Isian hanya diisi sekali dari akun yang dibuka; perubahan prop sesudahnya tidak menimpa ketikan pengguna.
	const initial = untrack(() => account);
	const kinds = Object.entries(accountKindText).map(([value, label]) => ({ value, label }));
	let name = $state(initial?.name ?? '');
	let code = $state(initial?.code ?? '');
	let kind = $state<AccountKind>(initial?.kind ?? 'expense');
	let suggestion = $state('');
	// Jenis terkunci setelah akun dipakai jurnal atau fitur lain, dan untuk akun yang bukan buatan pemilik.
	const kindLocked = initial !== null && (initial.has_entries || initial.origin !== 'owner');
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!name.trim()) found.name = text.accountNameRequired;
		if (initial && !code.trim()) found.code = text.codeRequired;
		return found;
	}

	$effect(() => {
		if (initial) return;
		const chosen = kind;
		ledgerApi
			.suggestedCode(chosen)
			.then((result) => (suggestion = result.code))
			.catch(() => (suggestion = ''));
	});

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		try {
			if (initial) {
				const change: AccountChange = { name: name.trim(), code: code.trim() };
				if (!kindLocked) change.kind = kind;
				onsaved(await ledgerApi.changeAccount(initial.id, change));
			} else {
				onsaved(await ledgerApi.createAccount(name.trim(), kind, code.trim() || null));
			}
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
	<FormPage wide title={initial ? text.editAccountTitle : text.newAccountTitle} {busy} {onclose}>
		{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
		<FormFields>
			<TextField
				label={text.accountCode}
				bind:value={code}
				maxlength={20}
				placeholder={initial ? '' : suggestion}
				hint={initial || !suggestion ? text.codeHint : format(text.suggestedCodeHint, { code: suggestion })}
				error={errors.get('code')}
				required={initial !== null}
			/>
			<TextField label={text.accountName} bind:value={name} maxlength={120} required error={errors.get('name')} />
			<SelectField label={text.accountKind} bind:value={kind} options={kinds} disabled={kindLocked} hint={kindLocked ? text.kindLocked : undefined} />
			<FormWide>
				<dl class="grid gap-2 rounded-lg border border-brand-line p-3 text-sm" aria-label={text.kindHelpTitle}>
					{#each kinds as item (item.value)}
						<div class={item.value === kind ? 'font-medium text-brand-ink' : 'text-brand-muted'}>
							<dt class="inline font-semibold">{item.label}:</dt>
							<dd class="inline">{accountKindHelp[item.value]}</dd>
						</div>
					{/each}
				</dl>
			</FormWide>
		</FormFields>
		{#snippet footer()}
			<SaveButton label={text.create} {busy} onclick={() => void save()} />
			<CancelButton disabled={busy} onclick={onclose} />
		{/snippet}
	</FormPage>
</FormShell>
