<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { formatDate, formatMonthYear } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import VoidableDetail from '$mgmt/detail-list/VoidableDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { salesTaxApi, type TaxPayment } from '$mgmt/sales-tax/api';
	import { taxText as text } from '$mgmt/text';

	let record = $state<TaxPayment | null>(null);
	let funds = $state<CashAccount[]>([]);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canVoid = $derived(account.permissions.has('tax.manage'));
	const outletName = $derived(account.me?.outlets.find((item) => item.id === record?.outlet_id)?.name ?? '');
	const fundName = $derived(funds.find((item) => item.id === record?.cash_account_id)?.name ?? '');

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.paidOn, value: formatDate(record.paid_on) },
			{ label: text.period, value: formatMonthYear(record.tax_period) },
			{ label: text.paidFrom, value: fundName },
			{ label: text.branch, value: outletName },
			...(record.reference ? [{ label: text.reference, value: record.reference }] : []),
			{ label: text.amount, value: formatRupiah(record.amount), strong: true }
		];
	});

	const texts = $derived({
		details: text.details,
		voided: text.voided,
		void: text.voidAction,
		confirmTitle: text.voidTitle,
		confirmBody: record ? format(text.voidBody, { amount: formatRupiah(record.amount), period: formatMonthYear(record.tax_period) }) : '',
		confirm: text.voidConfirm,
		done: text.voidDone,
		retry: text.retry,
		backToList: text.backToList
	});

	async function load(): Promise<void> {
		problem = '';
		try {
			[record, funds] = await Promise.all([salesTaxApi.payment(id), ledgerApi.cashAccounts()]);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function voidRecord(): Promise<void> {
		record = await salesTaxApi.void(id);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<VoidableDetail title={text.payments} backHref="/pajak" {details} loaded={record !== null} voided={record?.voided ?? false} {canVoid} {problem} {texts} onretry={() => void load()} onvoid={voidRecord} />
