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
	import { formatRupiah } from '$lib/format/currency';
	import { formatDateTime } from '$lib/format/datetime';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import type { CashAccount } from '$mgmt/ledger/api';
	import { payrollRunsApi, type Run, type RunLine, type RunPayment } from '$mgmt/payroll/api';
	import { runStatus } from '$mgmt/payroll/run-status';
	import { payrollText as text, runStatusText } from '$mgmt/text';

	let run = $state<Run | null>(null);
	let payments = $state<RunPayment[]>([]);
	let funds = $state<CashAccount[]>([]);
	let problem = $state('');
	let actionBusy = $state(false);
	let actionError = $state('');
	let approving = $state(false);
	let voiding = $state(false);

	let voidingPayment = $state<RunPayment | null>(null);

	const id = $derived(page.params.id ?? '');
	const canManage = $derived(account.permissions.has('payroll.manage'));
	const canApprove = $derived(account.permissions.has('payroll.approve'));
	const remaining = $derived(run ? Number(run.total_net) - Number(run.paid_amount) : 0);
	const periodLabel = $derived(run ? `${formatDate(run.period_start)} – ${formatDate(run.period_end)}` : '');
	const fundName = (fundId: string): string => funds.find((fund) => fund.id === fundId)?.name ?? '';

	const details = $derived.by((): Detail[] => {
		if (!run) return [];
		const status = runStatus(run);
		return [
			{ label: text.status, value: runStatusText[status] ?? status },
			{ label: text.branch, value: account.me?.outlets.find((outlet) => outlet.id === run?.outlet_id)?.name ?? '' },
			{ label: text.employees, value: String(run.employee_count) },
			{ label: text.calculatedAt, value: formatDateTime(run.calculated_at) },
			{ label: text.totalNet, value: formatRupiah(run.total_net), strong: run.status !== 'approved' },
			...(run.status === 'approved'
				? [
						{ label: text.paid, value: formatRupiah(run.paid_amount) },
						{ label: text.remaining, value: formatRupiah(String(remaining)), strong: true }
					]
				: [])
		];
	});

	const lineColumns: Column<RunLine>[] = [
		{ key: 'name', label: text.employees, value: (row) => row.employee_name, align: 'left' },
		{ key: 'state', label: text.status, value: (row) => (row.missing.length > 0 ? text.missing : ''), align: 'left', class: () => 'text-danger-700' },
		{ key: 'earnings', label: text.earnings, value: (row) => formatRupiah(row.earnings), align: 'right' },
		{ key: 'deductions', label: text.deductions, value: (row) => formatRupiah(row.deductions), align: 'right' },
		{ key: 'net', label: text.netPay, value: (row) => formatRupiah(row.net_pay), align: 'right', class: () => 'font-semibold' }
	];
	const paymentColumns: Column<RunPayment>[] = [
		{ key: 'date', label: text.paidOn, value: (row) => formatDate(row.paid_on), align: 'left' },
		{ key: 'from', label: text.paidFrom, value: (row) => fundName(row.cash_account_id), align: 'left' },
		{ key: 'state', label: text.status, value: (row) => (row.voided ? text.voidedPayment : ''), align: 'left' },
		{ key: 'amount', label: text.amount, value: (row) => formatRupiah(row.amount), align: 'right', class: (row) => (row.voided ? 'text-brand-muted line-through' : '') }
	];

	async function load(): Promise<void> {
		problem = '';
		try {
			const [found, list] = await Promise.all([payrollRunsApi.get(id), payrollRunsApi.payments(id)]);
			run = found;
			payments = list.payments;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function loadFunds(): Promise<void> {
		if (!canApprove) return;
		try {
			funds = await payrollRunsApi.fundAccounts();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function act(action: (current: Run) => Promise<Run>, done: string): Promise<boolean> {
		if (!run) return false;
		actionBusy = true;
		actionError = '';
		try {
			run = await action(run);
			toast.show(done, 'ok');
			return true;
		} catch (error) {
			actionError = userMessage(error);
			return false;
		} finally {
			actionBusy = false;
		}
	}

	async function recalculate(): Promise<void> {
		await act((current) => payrollRunsApi.recalculate(current.id, current.etag), text.recalculated);
		if (actionError) problem = actionError;
	}

	async function confirmVoidPayment(): Promise<void> {
		if (!run || !voidingPayment) return;
		actionBusy = true;
		actionError = '';
		try {
			await payrollRunsApi.voidPayment(run.id, voidingPayment.id);
			voidingPayment = null;
			toast.show(text.voidPaymentDone, 'ok');
			await load();
		} catch (error) {
			actionError = userMessage(error);
		} finally {
			actionBusy = false;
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

<PageHeader title={run ? periodLabel : text.runs}>
	{#snippet leading()}
		<Button label={text.backToRuns} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/penggajian')} />
	{/snippet}
	{#snippet actions()}
		{#if run?.status === 'draft' && canManage}<Button label={text.recalculate} icon="refresh" loading={actionBusy && !approving} onclick={() => void recalculate()} />{/if}
		{#if run?.status === 'draft' && canApprove}<Button label={text.approve} icon="check" variant="primary" disabled={run.incomplete_count > 0} onclick={() => (approving = true)} />{/if}
		{#if run?.status === 'approved' && canApprove && remaining > 0}<Button label={text.pay} icon="cash" variant="primary" href={`/penggajian/${id}/bayar`} />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{/if}
	{#if !run && !problem}
		<Card><SkeletonList rows={6} /></Card>
	{:else if run}
		{#if run.status === 'draft' && run.incomplete_count > 0}
			<Banner tone="warning" icon="alert-triangle" title={format(text.incompleteTitle, { count: run.incomplete_count })}>{text.incompleteBody}</Banner>
		{/if}
		<Card>
			<CardHeader title={text.summary} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		<Card padded={false}>
			<CardHeader title={text.slips} description={text.slipsDescription} divided />
			<DataTable columns={lineColumns} rows={run.lines} rowKey={(row) => row.id} onopen={(row) => void goto(`/penggajian/${id}/slip/${row.id}`)} />
		</Card>
		{#if run.status === 'approved'}
			<Card padded={false}>
				<CardHeader title={text.payments} description={text.paymentsDescription} divided />
				{#if payments.length === 0}
					<p class="p-4 text-base text-brand-muted">{text.noPayments}</p>
				{:else}
					<DataTable columns={paymentColumns} rows={payments} rowKey={(row) => row.id}>
						{#snippet cell(payment, column)}
							{#if column.key === 'state'}
								{#if payment.voided}<Badge tone="warning">{text.voidedPayment}</Badge>{/if}
							{:else}
								{column.value(payment)}
							{/if}
						{/snippet}
						{#snippet actions(payment)}
							{#if canApprove && !payment.voided}<Button label={text.voidPayment} icon="arrow-back-up" compact onclick={() => (voidingPayment = payment)} />{/if}
						{/snippet}
					</DataTable>
				{/if}
			</Card>
		{/if}
		{#if run.status !== 'voided' && canApprove}
			<div><Button label={text.voidRun} icon="ban" variant="tertiary" onclick={() => (voiding = true)} /></div>
		{/if}
	{/if}
</div>

<ConfirmDialog
	open={approving}
	title={text.approveTitle}
	confirmLabel={text.approveConfirm}
	busy={actionBusy}
	error={actionError}
	onconfirm={async () => {
		if (await act((current) => payrollRunsApi.approve(current.id, current.etag), text.approved)) approving = false;
	}}
	oncancel={() => (approving = false)}
>
	{#if run}<p>{format(text.approveBody, { amount: formatRupiah(run.total_net), count: run.employee_count })}</p>{/if}
</ConfirmDialog>

<ConfirmDialog
	open={voiding}
	title={text.voidRunTitle}
	confirmLabel={text.voidRunConfirm}
	danger
	busy={actionBusy}
	error={actionError}
	onconfirm={async () => {
		if (await act((current) => payrollRunsApi.void(current.id, current.etag), text.voided)) voiding = false;
	}}
	oncancel={() => (voiding = false)}
>
	<p>{format(text.voidRunBody, { period: periodLabel })}</p>
</ConfirmDialog>

<ConfirmDialog
	open={voidingPayment !== null}
	title={text.voidPaymentTitle}
	confirmLabel={text.voidPaymentConfirm}
	danger
	busy={actionBusy}
	error={actionError}
	onconfirm={() => void confirmVoidPayment()}
	oncancel={() => (voidingPayment = null)}
>
	{#if voidingPayment}<p>{format(text.voidPaymentBody, { amount: formatRupiah(voidingPayment.amount), date: formatDate(voidingPayment.paid_on) })}</p>{/if}
</ConfirmDialog>
