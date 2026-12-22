<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { account } from '$mgmt/account.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { managedTexts, removeTexts } from '$mgmt/detail-list/managed-texts';
	import { expenseCategoriesApi, type ExpenseCategory } from '$mgmt/payables/api';
	import { expenseCategoryText as text } from '$mgmt/text';

	let record = $state<ExpenseCategory | null>(null);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('expense_category.manage'));

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.name, value: record.name }
		];
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			record = await expenseCategoriesApi.get(id);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function archive(): Promise<void> {
		if (record) record = await expenseCategoriesApi.archive(record.id, record.etag);
	}

	async function remove(): Promise<void> {
		if (record) await expenseCategoriesApi.remove(record.id, record.etag);
	}

	async function restore(): Promise<void> {
		if (record) record = await expenseCategoriesApi.restore(record.id, record.etag);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.title}
	backHref="/kategori-pengeluaran"
	{details}
	loaded={record !== null}
	archived={record?.archived ?? false}
	{problem}
	texts={{ ...managedTexts(text, record?.name ?? ''), remove: removeTexts(record?.name ?? '') }}
	editHref={canManage ? `/kategori-pengeluaran/${id}/ubah` : undefined}
	onretry={() => void load()}
	onarchive={canManage ? archive : undefined}
	onrestore={canManage ? restore : undefined}
	onremove={canManage ? remove : undefined}
/>
