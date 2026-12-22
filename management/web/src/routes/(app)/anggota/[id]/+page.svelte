<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import { membersApi, type Member } from '$mgmt/members/api';
	import { listColumns, membersText as text } from '$mgmt/text';

	let record = $state<Member | null>(null);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('member.manage'));
	const branches = $derived.by(() => {
		if (!record || record.outlet_ids.length === 0) return text.allBranches;
		const names = record.outlet_ids.map((outletId) => account.me?.outlets.find((outlet) => outlet.id === outletId)?.name).filter((name): name is string => !!name);
		return names.length > 0 ? names.join(', ') : format(text.someBranches, { count: record.outlet_ids.length });
	});

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: listColumns.name, value: record.you ? `${record.name} (${text.you})` : record.name },
			{ label: text.role, value: record.role_name },
			{ label: listColumns.branch, value: branches }
		];
	});

	// shortcut: anggota dibaca dari daftar lengkap lalu dicari per ID karena belum ada rute ambil satu anggota; ganti bila jumlahnya besar.
	async function load(): Promise<void> {
		problem = '';
		try {
			const found = (await membersApi.members()).find((item) => item.id === id);
			if (!found) {
				problem = text.memberMissing;
				return;
			}
			record = found;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function revoke(): Promise<void> {
		if (!record) return;
		await membersApi.revoke(record.id);
		void goto('/anggota', { replaceState: true });
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.title}
	backHref="/anggota"
	{details}
	loaded={record !== null}
	archived={false}
	{problem}
	texts={{
		details: text.details,
		retry: text.retryLoad,
		backToList: text.memberBackToList,
		edit: text.edit,
		archive: { label: text.revoke, title: format(text.revokeTitle, { name: record?.name ?? '' }), body: text.revokeBody, confirm: text.revokeConfirm, done: text.revokedDone }
	}}
	editHref={canManage ? `/anggota/${id}/ubah` : undefined}
	onretry={() => void load()}
	onarchive={canManage && record && !record.you ? revoke : undefined}
/>
