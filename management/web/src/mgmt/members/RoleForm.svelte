<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import CheckRow from '$lib/components/form/CheckRow.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { membersText as text } from '../text';
	import { membersApi, type PermissionGroup } from './api';

	/** Membuat peran baru (tanpa roleId) atau mengubah nama dan izin peran yang ada. */
	let { roleId = null, onsaved, onclose }: { roleId?: string | null; onsaved: () => void; onclose: () => void } = $props();

	let groups = $state<PermissionGroup[]>([]);
	let name = $state('');
	let permissions = $state<string[]>([]);
	let loading = $state(true);
	const errors = new FormValidation(findProblems);
	let error = $state('');
	let busy = $state(false);

	function togglePermission(key: string): void {
		permissions = permissions.includes(key) ? permissions.filter((item) => item !== key) : [...permissions, key];
	}

	function findProblems(): Record<string, string> {
		return name.trim() ? {} : { name: text.roleNameRequired };
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		error = '';
		try {
			if (roleId) await membersApi.changeRole(roleId, name.trim(), permissions);
			else await membersApi.createRole(name.trim(), permissions);
			onsaved();
		} catch (failure) {
			error = userMessage(failure);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		Promise.all([membersApi.roles(), membersApi.permissions()])
			.then(([roles, found]) => {
				groups = found;
				const role = roles.find((item) => item.id === roleId);
				if (roleId && !role) error = text.loadFailed;
				if (role) {
					name = role.name;
					permissions = [...role.permissions];
				}
			})
			.catch((failure: unknown) => (error = userMessage(failure, text.loadFailed)))
			.finally(() => (loading = false));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={roleId ? text.editRoleTitle : text.newRoleTitle} {busy} {onclose}>
	{#if error}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{error}</Banner></div>{/if}
	<FormFields>
		<FormWide><TextField label={text.roleName} bind:value={name} maxlength={60} required error={errors.get('name')} /></FormWide>
	</FormFields>
	{#each groups as group (group.key)}
		<FormFields title={group.label} choices>
			{#each group.permissions as permission (permission.key)}
				<CheckRow label={permission.label} hint={permission.explanation} checked={permissions.includes(permission.key)} onchange={() => togglePermission(permission.key)} />
			{/each}
		</FormFields>
	{/each}
	{#snippet footer()}
		<SaveButton label={text.save} {busy} disabled={loading} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
