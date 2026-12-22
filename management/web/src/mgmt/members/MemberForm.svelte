<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import CheckRow from '$lib/components/form/CheckRow.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import { format } from '$lib/text/format';
	import { account } from '../account.svelte';
	import { membersText as text } from '../text';
	import { membersApi, type Candidate, type Member, type Role } from './api';

	/** Mengundang anggota baru (tanpa memberId) atau mengubah peran dan cabang anggota yang ada. */
	let { memberId = null, personId: chosenPersonId = '', onsaved, onclose }: { memberId?: string | null; personId?: string; onsaved: () => void; onclose: () => void } = $props();

	const outlets = $derived(account.me?.outlets ?? []);
	let member = $state<Member | null>(null);
	let roles = $state<Role[]>([]);
	let candidates = $state<Candidate[]>([]);
	// svelte-ignore state_referenced_locally
	let personId = $state(chosenPersonId);
	let roleId = $state('');
	let outletIds = $state<string[]>([]);
	let loading = $state(true);
	const errors = new FormValidation(findProblems);
	let error = $state('');
	let busy = $state(false);

	const roleOptions = $derived(roles.map((role) => ({ value: role.id, label: role.name })));
	const personOptions = $derived(candidates.map((candidate) => ({ value: candidate.pos_user_id, label: candidate.management_access ? candidate.name : format(text.withoutAccess, { name: candidate.name }) })));

	function toggleOutlet(id: string): void {
		outletIds = outletIds.includes(id) ? outletIds.filter((item) => item !== id) : [...outletIds, id];
	}

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!memberId && !personId) found.person = text.choosePersonRequired;
		if (!roleId) found.role = text.chooseRoleRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		error = '';
		try {
			if (memberId) await membersApi.change(memberId, roleId, outletIds);
			else await membersApi.invite(personId, roleId, outletIds);
			onsaved();
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		Promise.all([membersApi.members(), membersApi.roles(), membersApi.candidates()])
			.then(([members, found, people]) => {
				roles = found;
				candidates = people;
				member = members.find((item) => item.id === memberId) ?? null;
				if (memberId && !member) error = text.loadFailed;
				if (member) {
					roleId = member.role_id;
					outletIds = [...member.outlet_ids];
				}
			})
			.catch((failure: unknown) => (error = userMessage(failure, text.loadFailed)))
			.finally(() => (loading = false));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={memberId ? format(text.editMemberTitle, { name: member?.name ?? '' }) : text.inviteTitle} {busy} {onclose}>
	{#if error}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{error}</Banner></div>{/if}
	<FormFields>
		{#if !memberId}
			<p class="text-sm text-brand-muted">{text.inviteHint}</p>
			{#if !loading && personOptions.length === 0}
				<Banner>{text.noCandidates}</Banner>
			{:else}
				<SelectField label={text.person} bind:value={personId} options={personOptions} empty={text.choosePerson} error={errors.get('person')} required />
			{/if}
		{/if}
		<SelectField label={text.role} bind:value={roleId} options={roleOptions} empty={text.chooseRole} error={errors.get('role')} required />
		{#if outlets.length > 1}
			<fieldset class="flex flex-col gap-1">
				<legend class="mb-1 text-sm font-semibold">{text.branches}</legend>
				<CheckRow label={text.allBranches} checked={outletIds.length === 0} onchange={() => (outletIds = [])} />
				{#each outlets as outlet (outlet.id)}
					<CheckRow label={outlet.name} checked={outletIds.includes(outlet.id)} onchange={() => toggleOutlet(outlet.id)} />
				{/each}
			</fieldset>
		{/if}
		{#if !memberId && candidates.some((candidate) => candidate.pos_user_id === personId && !candidate.management_access)}<Banner tone="warning" icon="alert-triangle">{text.inviteNeedsPermission}</Banner>{/if}
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} disabled={loading} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
