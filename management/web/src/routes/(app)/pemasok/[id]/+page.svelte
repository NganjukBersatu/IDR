<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { account } from '$mgmt/account.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { managedTexts, removeTexts } from '$mgmt/detail-list/managed-texts';
	import { suppliersApi, type Supplier } from '$mgmt/payables/api';
	import { supplierText as text } from '$mgmt/text';

	let record = $state<Supplier | null>(null);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('supplier.manage'));
	const branchName = $derived(record?.outlet_id ? (account.me?.outlets.find((outlet) => outlet.id === record?.outlet_id)?.name ?? '') : text.allBranches);

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.name, value: record.name },
			{ label: text.branch, value: branchName },
			{ label: text.phone, value: record.phone ?? '-' },
			{ label: text.note, value: record.note ?? '-' }
		];
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			record = await suppliersApi.get(id);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function archive(): Promise<void> {
		if (record) record = await suppliersApi.archive(record.id, record.etag);
	}

	async function remove(): Promise<void> {
		if (record) await suppliersApi.remove(record.id, record.etag);
	}

	async function restore(): Promise<void> {
		if (record) record = await suppliersApi.restore(record.id, record.etag);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.title}
	backHref="/pemasok"
	{details}
	loaded={record !== null}
	archived={record?.archived ?? false}
	{problem}
	texts={{ ...managedTexts(text, record?.name ?? ''), remove: removeTexts(record?.name ?? '') }}
	editHref={canManage ? `/pemasok/${id}/ubah` : undefined}
	onretry={() => void load()}
	onarchive={canManage ? archive : undefined}
	onrestore={canManage ? restore : undefined}
	onremove={canManage ? remove : undefined}
/>
