<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate, todayIso } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { expenseCategoriesApi, payablesApi, suppliersApi, type FundAccount, type Payable, type PayablePayment } from '$mgmt/payables/api';
	import { payableKindText, payableStatusText, payableText as text } from '$mgmt/text';

	// shortcut: nama pemasok dan kategori dibaca dari 100 baris pertama; ganti dengan ambil per ID bila jumlahnya melewati itu.
	const NAMES_LIMIT = 100;

	let payable = $state<Payable | null>(null);
	let payments = $state<PayablePayment[]>([]);
	let supplierName = $state('');
	let categoryName = $state('');
	let funds = $state<FundAccount[]>([]);
	let problem = $state('');

	let voidingPayment = $state<PayablePayment | null>(null);
	let voidingPayable = $state(false);
	let voidBusy = $state(false);
	let voidError = $state('');

	const id = $derived(page.params.id ?? '');
	const canRecord = $derived(account.permissions.has('payable.record'));
	const canPay = $derived(account.permissions.has('payable.pay'));
	const open = $derived(payable !== null && payable.status !== 'void');
	const overdue = $derived(payable !== null && payable.due_date !== null && payable.due_date < todayIso() && (payable.status === 'unpaid' || payable.status === 'partial'));
	const fundName = (fundId: string | null): string => (fundId ? (funds.find((fund) => fund.id === fundId)?.name ?? '') : text.fromCashier);

	const details = $derived.by((): Detail[] => {
		if (!payable) return [];
		const outlet = account.me?.outlets.find((item) => item.id === payable?.outlet_id)?.name ?? '';
		return [
			{ label: text.status, value: overdue ? text.overdue : (payableStatusText[payable.status] ?? payable.status), danger: overdue },
			{ label: text.kind, value: payableKindText[payable.kind] ?? payable.kind },
			{ label: text.branch, value: outlet },
			{ label: text.supplier, value: payable.supplier_id ? supplierName : text.noSupplier },
			...(payable.item_kind === 'stock' ? [{ label: text.itemKind, value: text.itemStock }] : [{ label: text.category, value: payable.category_id ? categoryName : text.otherExpense }]),
			...(payable.reference ? [{ label: text.reference, value: payable.reference }] : []),
			{ label: text.documentDate, value: formatDate(payable.document_date) },
			{ label: text.dueDate, value: payable.due_date ? formatDate(payable.due_date) : text.noDueDate, danger: overdue },
			{ label: text.amount, value: formatRupiah(payable.amount) },
			{ label: text.paid, value: formatRupiah(payable.paid_amount) },
			// Tagihan batal tidak lagi menjadi utang, jadi sisanya tidak ditampilkan.
			...(payable.status === 'void' ? [] : [{ label: text.remaining, value: formatRupiah(payable.remaining_amount), strong: true }])
		];
	});

	const paymentColumns: Column<PayablePayment>[] = [
		{ key: 'date', label: text.paidOn, value: (row) => formatDate(row.paid_on), align: 'left' },
		{ key: 'from', label: text.paidFrom, value: (row) => fundName(row.fund_account_id), align: 'left' },
		{ key: 'note', label: text.note, value: (row) => row.note ?? '', align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'text-brand-muted line-through' : '') }
	];

	async function load(): Promise<void> {
		problem = '';
		try {
			const [found, list] = await Promise.all([payablesApi.get(id), payablesApi.payments(id)]);
			payable = found;
			payments = list.payments;
			await loadNames(found);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function loadNames(found: Payable): Promise<void> {
		const [suppliers, categories] = await Promise.all([
			found.supplier_id ? suppliersApi.list(false, null, NAMES_LIMIT) : null,
			found.category_id ? expenseCategoriesApi.list(null, NAMES_LIMIT) : null
		]);
		supplierName = suppliers?.suppliers.find((supplier) => supplier.id === found.supplier_id)?.name ?? '';
		categoryName = categories?.categories.find((category) => category.id === found.category_id)?.name ?? '';
	}

	async function loadFunds(): Promise<void> {
		if (!canPay) return;
		try {
			funds = await payablesApi.fundAccounts();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function confirmVoidPayment(): Promise<void> {
		if (!voidingPayment || !payable) return;
		voidBusy = true;
		voidError = '';
		try {
			await payablesApi.voidPayment(payable.id, voidingPayment.id);
			voidingPayment = null;
			toast.show(text.voidPaymentDone, 'ok');
			await load();
		} catch (error) {
			voidError = userMessage(error);
		} finally {
			voidBusy = false;
		}
	}

	async function confirmVoidPayable(): Promise<void> {
		if (!payable) return;
		voidBusy = true;
		voidError = '';
		try {
			payable = await payablesApi.void(payable.id, payable.etag);
			voidingPayable = false;
			toast.show(text.voidPayableDone, 'ok');
		} catch (error) {
			voidError = userMessage(error);
		} finally {
			voidBusy = false;
		}
	}

	$effect(() => {
		void id;
		void load();
	});

	$effect(() => {
		void loadFunds();
	});
</script>

<PageHeader title={payable?.description ?? text.title}>
	{#snippet leading()}
		<Button label={text.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/tagihan')} />
	{/snippet}
	{#snippet actions()}
		{#if open && canRecord}<Button label={text.edit} icon="pencil" href={`/tagihan/${id}/ubah`} />{/if}
		{#if open && canPay && Number(payable?.remaining_amount) > 0}<Button label={text.pay} icon="cash" variant="primary" href={`/tagihan/${id}/bayar`} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !payable}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<CardHeader title={text.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		<Card padded={false}>
			<CardHeader title={text.payments} description={text.paymentsDescription} divided />
			{#if payments.length === 0}
				<p class="p-4 text-base text-brand-muted">{text.noPayments}</p>
			{:else}
				<DataTable columns={paymentColumns} rows={payments} rowKey={(row) => row.id}>
					{#snippet actions(payment)}
						{#if payment.voided}
							<Badge tone="warning">{text.voidedPayment}</Badge>
						{:else if canPay && payment.source === 'manual'}
							<Button label={text.voidPayment} icon="arrow-back-up" variant="tertiary" compact onclick={() => (voidingPayment = payment)} />
						{/if}
					{/snippet}
				</DataTable>
			{/if}
		</Card>
		{#if open && canRecord}
			<div><Button label={text.voidPayable} icon="ban" variant="tertiary" onclick={() => (voidingPayable = true)} /></div>
		{/if}
	{/if}
</div>

<ConfirmDialog
	open={voidingPayment !== null}
	title={text.voidPaymentTitle}
	confirmLabel={text.voidPaymentConfirm}
	danger
	busy={voidBusy}
	error={voidError}
	onconfirm={() => void confirmVoidPayment()}
	oncancel={() => (voidingPayment = null)}
>
	{#if voidingPayment}<p>{format(text.voidPaymentBody, { amount: formatRupiah(voidingPayment.amount), date: formatDate(voidingPayment.paid_on) })}</p>{/if}
</ConfirmDialog>

<ConfirmDialog open={voidingPayable} title={text.voidPayableTitle} confirmLabel={text.voidPayableConfirm} danger busy={voidBusy} error={voidError} onconfirm={() => void confirmVoidPayable()} oncancel={() => (voidingPayable = false)}>
	{#if payable}<p>{format(text.voidPayableBody, { name: payable.description, amount: formatRupiah(payable.amount) })}</p>{/if}
</ConfirmDialog>
