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
	import { formatDate } from '$lib/date/range';
	import { formatRupiah, rupiahInput } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { ledgerApi, type CashAccount } from '$mgmt/ledger/api';
	import { loansApi, type Loan, type LoanPayment } from '$mgmt/loans/api';
	import { loanStatus } from '$mgmt/loans/loan-status';
	import FixButton from '$mgmt/detail-list/FixButton.svelte';
	import { loanText as text } from '$mgmt/text';

	let loan = $state<Loan | null>(null);
	let payments = $state<LoanPayment[]>([]);
	let funds = $state<CashAccount[]>([]);
	let loading = $state(true);
	let problem = $state('');
	let request = 0;

	let busy = $state(false);
	let voidingPayment = $state<LoanPayment | null>(null);
	let voidingLoan = $state(false);
	let confirmError = $state('');

	const id = $derived(page.params.id ?? '');
	const canRecord = $derived(account.permissions.has('ledger.record'));
	const outletName = (outletId: string): string => account.me?.outlets.find((outlet) => outlet.id === outletId)?.name ?? '';
	const fundName = (fundId: string | null): string => funds.find((fund) => fund.id === fundId)?.name ?? '';
	const status = $derived(loan ? loanStatus(loan) : null);
	const activePayments = $derived(payments.filter((payment) => !payment.voided));
	// Pinjaman yang sudah dicicil tidak bisa diganti sebelum pembayarannya dibatalkan, sama seperti pembatalan.
	const fix = $derived(
		loan && !loan.voided && activePayments.length === 0
			? {
					path: '/pinjaman/baru',
					id: loan.id,
					values: {
						outlet_id: loan.outlet_id,
						lender: loan.lender,
						principal: rupiahInput(loan.principal),
						received_on: loan.received_on,
						due_on: loan.due_on ?? '',
						into: loan.cash_account_id ?? 'opening',
						description: loan.description
					}
				}
			: null
	);
	const details = $derived.by((): Detail[] => {
		if (!loan) return [];
		const rows: Detail[] = [
			{ label: text.status, value: status?.label ?? '', danger: status?.danger },
			{ label: text.branch, value: outletName(loan.outlet_id) },
			{ label: text.receivedOn, value: formatDate(loan.received_on) },
			{ label: text.receivedInto, value: loan.in_opening_balance ? text.openingBalance : fundName(loan.cash_account_id) },
			{ label: text.dueOn, value: loan.due_on ? formatDate(loan.due_on) : text.noDueDate }
		];
		if (loan.description) rows.push({ label: text.memo, value: loan.description });
		rows.push({ label: text.principal, value: formatRupiah(loan.principal) }, { label: text.paid, value: formatRupiah(loan.paid_principal) });
		if (!loan.voided) rows.push({ label: text.remaining, value: formatRupiah(loan.remaining), strong: true });
		return rows;
	});
	const columns: Column<LoanPayment>[] = [
		{ key: 'date', label: text.paidOn, value: (row) => formatDate(row.paid_on), align: 'left' },
		{ key: 'from', label: text.paidFrom, value: (row) => fundName(row.cash_account_id), align: 'left' },
		{ key: 'principal', label: text.principalPart, value: (row) => formatRupiah(row.principal), align: 'right' },
		{ key: 'interest', label: text.interest, value: (row) => formatRupiah(row.interest), align: 'right' },
		{ key: 'total', label: text.total, value: (row) => formatRupiah(String(Number(row.principal) + Number(row.interest))), align: 'right', class: (row) => (row.voided ? 'line-through text-brand-muted' : 'font-semibold') }
	];

	async function load(): Promise<void> {
		const mine = ++request;
		problem = '';
		try {
			const [found, paid, accounts] = await Promise.all([loansApi.get(id), loansApi.payments(id), ledgerApi.cashAccounts()]);
			if (mine !== request) return;
			loan = found;
			payments = paid.payments;
			funds = accounts;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	async function confirmVoidPayment(): Promise<void> {
		if (!loan || !voidingPayment) return;
		busy = true;
		confirmError = '';
		try {
			await loansApi.voidPayment(loan.id, voidingPayment.id);
			voidingPayment = null;
			toast.show(text.voidPaymentDone, 'ok');
			await load();
		} catch (error) {
			confirmError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	async function confirmVoidLoan(): Promise<void> {
		if (!loan) return;
		busy = true;
		confirmError = '';
		try {
			await loansApi.void(loan.id);
			voidingLoan = false;
			toast.show(text.voidLoanDone, 'ok');
			await load();
		} catch (error) {
			confirmError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		loading = true;
		void load();
	});
</script>

<PageHeader title={loan?.lender ?? text.title}>
	{#snippet leading()}
		<Button label={text.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/pinjaman')} />
	{/snippet}
	{#snippet actions()}
		{#if canRecord && fix}<FixButton {...fix} />{/if}
		{#if canRecord && loan && !loan.voided && Number(loan.remaining) > 0}<Button label={text.pay} icon="cash" variant="primary" href={`/pinjaman/${id}/bayar`} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading || !loan}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<CardHeader title={text.details}>
				{#snippet actions()}{#if loan?.voided}<Badge tone="neutral">{text.statusVoid}</Badge>{/if}{/snippet}
			</CardHeader>
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		<Card padded={false}>
			<CardHeader title={text.payments} description={text.paymentsDescription} divided />
			{#if payments.length === 0}
				<p class="p-4 text-base text-brand-muted">{text.noPayments}</p>
			{:else}
				<DataTable {columns} rows={payments} rowKey={(row) => row.id}>
					{#snippet actions(payment)}
						{#if payment.voided}
							<Badge tone="warning">{text.voidedPayment}</Badge>
						{:else if canRecord}
							<Button
								label={text.voidPayment}
								icon="arrow-back-up"
								variant="tertiary"
								compact
								onclick={() => {
									voidingPayment = payment;
									confirmError = '';
								}}
							/>
						{/if}
					{/snippet}
				</DataTable>
			{/if}
		</Card>
		{#if canRecord && !loan.voided && activePayments.length === 0}
			<div>
				<Button
					label={text.voidLoan}
					icon="ban"
					variant="tertiary"
					onclick={() => {
						voidingLoan = true;
						confirmError = '';
					}}
				/>
			</div>
		{/if}
	{/if}
</div>

<ConfirmDialog open={voidingPayment !== null} title={text.voidPaymentTitle} confirmLabel={text.voidPaymentConfirm} {busy} error={confirmError} onconfirm={() => void confirmVoidPayment()} oncancel={() => (voidingPayment = null)}>
	{#if voidingPayment}
		<p>{format(text.voidPaymentBody, { amount: formatRupiah(String(Number(voidingPayment.principal) + Number(voidingPayment.interest))), date: formatDate(voidingPayment.paid_on) })}</p>
	{/if}
</ConfirmDialog>

<ConfirmDialog open={voidingLoan} title={text.voidLoanTitle} confirmLabel={text.voidLoanConfirm} {busy} error={confirmError} onconfirm={() => void confirmVoidLoan()} oncancel={() => (voidingLoan = false)}>
	{#if loan}<p>{format(text.voidLoanBody, { lender: loan.lender, amount: formatRupiah(loan.principal) })}</p>{/if}
</ConfirmDialog>
