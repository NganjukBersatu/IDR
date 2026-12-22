<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import { membersApi, type PermissionGroup, type Role } from '$mgmt/members/api';
	import { listColumns, membersText as text } from '$mgmt/text';

	let record = $state<Role | null>(null);
	let groups = $state<PermissionGroup[]>([]);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('member.manage'));
	const permissionLabels = $derived(groups.flatMap((group) => group.permissions).filter((permission) => record?.permissions.includes(permission.key)).map((permission) => permission.label));

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.role, value: record.name },
			{ label: listColumns.members, value: format(text.membersCount, { count: record.members }) },
			{ label: text.permissionsLabel, value: record.owner ? text.ownerRoleHint : permissionLabels.length > 0 ? permissionLabels.join(', ') : text.noPermissions }
		];
	});

	// shortcut: peran dibaca dari daftar lengkap lalu dicari per ID karena belum ada rute ambil satu peran; ganti bila jumlahnya besar.
	async function load(): Promise<void> {
		problem = '';
		try {
			const [roles, permissions] = await Promise.all([membersApi.roles(), membersApi.permissions()]);
			const found = roles.find((item) => item.id === id);
			if (!found) {
				problem = text.roleMissing;
				return;
			}
			record = found;
			groups = permissions;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.title}
	backHref="/anggota?tab=roles"
	{details}
	loaded={record !== null}
	archived={false}
	{problem}
	texts={{ details: text.details, retry: text.retryLoad, backToList: text.memberBackToList, edit: text.edit }}
	editHref={canManage && record && !record.owner ? `/anggota/peran/${id}/ubah` : undefined}
	onretry={() => void load()}
/>
