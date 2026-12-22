<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import VoidableDetail from '$mgmt/detail-list/VoidableDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { otherReceiptsApi, type Receipt, type ReceiptChoices } from '$mgmt/other-receipts/api';
	import { otherReceiptText as text } from '$mgmt/text';

	let record = $state<Receipt | null>(null);
	let choices = $state<ReceiptChoices>({ cash_accounts: [], income_accounts: [] });
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canVoid = $derived(account.permissions.has('other_receipt.record'));
	const outletName = $derived(account.me?.outlets.find((item) => item.id === record?.outlet_id)?.name ?? '');
	const nameOf = (list: { id: string; name: string }[], itemId: string | null): string => list.find((item) => item.id === itemId)?.name ?? '';

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.date, value: formatDate(record.received_on) },
			{ label: text.memo, value: record.description },
			{ label: text.incomeAccount, value: nameOf(choices.income_accounts, record.income_account_id) },
			{ label: text.cashAccount, value: nameOf(choices.cash_accounts, record.cash_account_id) },
			{ label: text.branch, value: outletName },
			{ label: text.amount, value: formatRupiah(record.amount), strong: true }
		];
	});

	const texts = $derived({
		details: text.details,
		voided: text.voidedRow,
		void: text.void,
		confirmTitle: text.voidTitle,
		confirmBody: record ? format(text.voidBody, { description: record.description, amount: formatRupiah(record.amount), date: formatDate(record.received_on) }) : '',
		confirm: text.voidConfirm,
		done: text.voidDone,
		retry: text.retry,
		backToList: text.backToList
	});

	const fix = $derived(
		record && {
			path: '/penerimaan-lain/baru',
			id: record.id,
			values: { outletId: record.outlet_id, cashAccountId: record.cash_account_id, incomeAccountId: record.income_account_id, receivedOn: record.received_on, amount: rupiahInput(record.amount), description: record.description }
		}
	);

	async function load(): Promise<void> {
		problem = '';
		try {
			[record, choices] = await Promise.all([otherReceiptsApi.get(id), otherReceiptsApi.choices()]);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function voidRecord(): Promise<void> {
		record = await otherReceiptsApi.void(id);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<VoidableDetail title={record?.description ?? text.title} backHref="/penerimaan-lain" {details} loaded={record !== null} voided={record?.voided ?? false} {canVoid} {problem} {texts} fix={fix ?? undefined} onretry={() => void load()} onvoid={voidRecord} />
