<script lang="ts">
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import { formatDate } from '$lib/date/range';
	import { formatRupiah, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import VoidableDetail from '$mgmt/detail-list/VoidableDetail.svelte';
	import type { Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { capitalApi, type CapitalMovement } from '$mgmt/capital/api';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { capitalText as text, movementKindText } from '$mgmt/text';

	let record = $state<CapitalMovement | null>(null);
	let funds = $state<CashAccount[]>([]);
	let problem = $state('');

	const id = $derived(page.params.id ?? '');
	const canVoid = $derived(account.permissions.has('ledger.record'));
	const outletName = $derived(account.me?.outlets.find((item) => item.id === record?.outlet_id)?.name ?? '');
	const fundName = $derived(funds.find((item) => item.id === record?.cash_account_id)?.name ?? '');

	const details = $derived.by((): Detail[] => {
		if (!record) return [];
		return [
			{ label: text.kind, value: movementKindText[record.kind] ?? record.kind },
			{ label: text.date, value: formatDate(record.moved_on) },
			{ label: text.memo, value: record.description },
			{ label: text.account, value: fundName },
			{ label: text.branch, value: outletName },
			{ label: text.amount, value: formatRupiah(record.amount), strong: true }
		];
	});

	const texts = $derived({
		details: text.details,
		voided: text.voidedRow,
		void: text.void,
		confirmTitle: text.voidTitle,
		confirmBody: record ? format(text.voidBody, { kind: movementKindText[record.kind] ?? record.kind, amount: formatRupiah(record.amount), date: formatDate(record.moved_on) }) : '',
		confirm: text.voidConfirm,
		done: text.voidDone,
		retry: text.retry,
		backToList: text.backToList
	});

	const fix = $derived(
		record && {
			path: '/modal/baru',
			id: record.id,
			values: { kind: record.kind, outletId: record.outlet_id, cashAccountId: record.cash_account_id, movedOn: record.moved_on, amount: rupiahInput(record.amount), description: record.description }
		}
	);

	async function load(): Promise<void> {
		problem = '';
		try {
			[record, funds] = await Promise.all([capitalApi.get(id), ledgerApi.cashAccounts()]);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function voidRecord(): Promise<void> {
		record = await capitalApi.void(id);
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<VoidableDetail title={record?.description ?? text.title} backHref="/modal" {details} loaded={record !== null} voided={record?.voided ?? false} {canVoid} {problem} {texts} fix={fix ?? undefined} onretry={() => void load()} onvoid={voidRecord} />
