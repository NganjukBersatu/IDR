<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import Tabs from '$lib/components/tabs/Tabs.svelte';
	import { format } from '$lib/text/format';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { account } from '$mgmt/account.svelte';
	import { membersApi, type Candidate, type Member, type Role } from '$mgmt/members/api';
	import { listColumns, listTitles, membersText as text } from '$mgmt/text';

	let tab = $state(page.url.searchParams.get('tab') === 'roles' ? 'roles' : 'members');
	let members = $state<Member[]>([]);
	let roles = $state<Role[]>([]);
	let waiting = $state<Candidate[]>([]);
	let waitingProblem = $state('');
	let loading = $state(true);
	let problem = $state('');


	const tabs = $derived([
		{ key: 'members', label: text.membersTab, count: members.length },
		{ key: 'roles', label: text.rolesTab, count: roles.length }
	]);

	function branchLabel(ids: string[]): string {
		return ids.length === 0 ? text.allBranches : format(text.someBranches, { count: ids.length });
	}

	const memberColumns = [
		{ key: 'name', label: listColumns.name, value: (member: Member) => member.name },
		{ key: 'role', label: listColumns.role, align: 'left' as const, value: (member: Member) => member.role_name },
		{ key: 'branch', label: listColumns.branch, align: 'left' as const, value: (member: Member) => branchLabel(member.outlet_ids) }
	];
	const waitingColumns = [
		{ key: 'name', label: listColumns.name, value: (person: Candidate) => person.name },
		{ key: 'branch', label: listColumns.branch, align: 'left' as const, value: (person: Candidate) => account.me?.outlets.find((outlet) => outlet.id === person.outlet_id)?.name ?? text.allBranches }
	];
	const roleColumns = [
		{ key: 'name', label: listColumns.role, value: (role: Role) => role.name },
		{ key: 'members', label: listColumns.members, align: 'left' as const, value: (role: Role) => format(text.membersCount, { count: role.members }) }
	];

	async function load(): Promise<void> {
		loading = true;
		problem = '';
		try {
			[members, roles] = await Promise.all([membersApi.members(), membersApi.roles()]);
			void loadWaiting();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		} finally {
			loading = false;
		}
	}

	// Izin diberi di kasir, peran diberi di sini: daftar ini menyambungkan keduanya.
	async function loadWaiting(): Promise<void> {
		waitingProblem = '';
		try {
			await membersApi.refreshCandidates();
		} catch (error) {
			waitingProblem = userMessage(error, text.waitingRefreshFailed);
		}
		try {
			waiting = (await membersApi.candidates()).filter((person) => person.management_access);
		} catch (error) {
			waitingProblem = userMessage(error, text.loadFailed);
		}
	}

	$effect(() => {
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description}>
	{#snippet actions()}
		{#if tab === 'members'}
			<Button label={text.invite} icon="user-plus" variant="primary" href="/anggota/baru" />
		{:else}
			<Button label={text.newRole} icon="plus" variant="primary" href="/anggota/peran/baru" />
		{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	<Tabs {tabs} bind:value={tab} label={text.title} />
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}</Banner>
	{:else if tab === 'members'}
		{#if waitingProblem}<Banner tone="warning" icon="alert-triangle">{waitingProblem}</Banner>{/if}
		{#if waiting.length > 0}
			<ListCard title={text.waitingTitle} description={text.waitingHint}>
				<DataTable unit="orang" columns={waitingColumns} rows={waiting} rowKey={(person) => person.pos_user_id} loading={false} onopen={(person) => void goto(`/anggota/baru?orang=${person.pos_user_id}`)} />
			</ListCard>
		{/if}
		<ListCard title={listTitles.members}>
			<DataTable unit="anggota" columns={memberColumns} rows={members} rowKey={(member) => member.id} {loading} onopen={(member) => void goto(`/anggota/${member.id}`)}>
				{#snippet first(member)}
					<span class="flex items-center gap-2">{member.name}{#if member.you}<Badge>{text.you}</Badge>{/if}</span>
				{/snippet}
			</DataTable>
		</ListCard>
	{:else}
		<ListCard title={listTitles.roles}>
			<DataTable unit="peran" columns={roleColumns} rows={roles} rowKey={(role) => role.id} {loading} onopen={(role) => void goto(`/anggota/peran/${role.id}`)} />
		</ListCard>
	{/if}
</div>

