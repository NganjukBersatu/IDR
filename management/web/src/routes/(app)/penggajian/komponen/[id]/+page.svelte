<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { account } from '$mgmt/account.svelte';
	import ManagedDetail from '$mgmt/detail-list/ManagedDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { managedTexts, removeTexts } from '$mgmt/detail-list/managed-texts';
	import { componentsApi, type PayrollComponent } from '$mgmt/payroll/api';
	import { amountTypeText, componentKindText, componentText as text, deductionAccountText } from '$mgmt/text';

	let record = $state<PayrollComponent | null>(null);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('payroll.manage'));

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.name, value: record.name },
			{ label: text.kind, value: componentKindText[record.kind] ?? record.kind },
			{ label: text.amountType, value: amountTypeText[record.amount_type] ?? record.amount_type },
			...(record.kind === 'deduction' && record.deduction_account ? [{ label: text.deductionAccount, value: deductionAccountText[record.deduction_account] ?? record.deduction_account }] : [])
		];
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			record = await componentsApi.get(id);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function archive(): Promise<void> {
		if (record) record = await componentsApi.archive(record.id, record.etag);
	}

	async function remove(): Promise<void> {
		if (record) await componentsApi.remove(record.id, record.etag);
	}

	async function restore(): Promise<void> {
		if (record) record = await componentsApi.restore(record.id, record.etag);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<ManagedDetail
	title={record?.name ?? text.title}
	backHref="/penggajian/komponen"
	{details}
	loaded={record !== null}
	archived={record?.archived ?? false}
	{problem}
	texts={{ ...managedTexts(text, record?.name ?? ''), remove: removeTexts(record?.name ?? '') }}
	editHref={canManage ? `/penggajian/komponen/${id}/ubah` : undefined}
	onretry={() => void load()}
	onarchive={canManage ? archive : undefined}
	onrestore={canManage ? restore : undefined}
	onremove={canManage ? remove : undefined}
/>
