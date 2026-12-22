<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import { managedTexts } from '$mgmt/detail-list/managed-texts';
	import { ledgerApi, type AccountDetail } from '$mgmt/ledger/api';
	import { accountKindHelp, accountKindText, ledgerText as text } from '$mgmt/text';

	let record = $state<AccountDetail | null>(null);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('ledger.accounts'));
	// Akun yang mengikuti pengaturan lain diubah di sumbernya; akun pencatatan otomatis hanya bisa diganti nama dan kodenya.
	const renamable = $derived(record?.origin === 'owner' || record?.origin === 'system');
	const owned = $derived(record?.origin === 'owner');
	const canRemove = $derived(canManage && owned && record !== null && !record.has_entries);
	const note = $derived.by(() => {
		if (!record) return undefined;
		if (record.origin === 'system') return text.systemNote;
		if (record.origin === 'linked') return text.linkedNote;
		return record.has_entries ? text.usedAccount : undefined;
	});

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.code, value: record.code },
			{ label: text.account, value: record.name },
			{ label: text.kind, value: `${accountKindText[record.kind] ?? record.kind}. ${accountKindHelp[record.kind] ?? ''}` },
			...(record.origin === 'owner' ? [{ label: text.history, value: record.has_entries ? text.usedShort : text.unusedAccount }] : [])
		];
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			record = await ledgerApi.account(id);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function archive(): Promise<void> {
		if (record) record = await ledgerApi.changeAccount(record.id, { archived: true });
	}

	async function restore(): Promise<void> {
		if (record) record = await ledgerApi.changeAccount(record.id, { archived: false });
	}

	async function remove(): Promise<void> {
		if (record) await ledgerApi.deleteAccount(record.id);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.accounts}
	backHref="/pembukuan/akun"
	{details}
	{note}
	loaded={record !== null}
	archived={record?.archived ?? false}
	{problem}
	texts={{
		...managedTexts({ ...text, backToList: text.accountBackToList, edit: text.edit }, record?.name ?? ''),
		remove: { label: text.deleteLabel, title: text.deleteTitle, body: format(text.deleteBody, { name: record?.name ?? '' }), confirm: text.deleteConfirm, done: text.deletedDone }
	}}
	editHref={canManage && renamable ? `/pembukuan/akun/${id}/ubah` : undefined}
	onretry={() => void load()}
	onarchive={canManage && owned ? archive : undefined}
	onrestore={canManage && owned ? restore : undefined}
	onremove={canRemove ? remove : undefined}
/>
