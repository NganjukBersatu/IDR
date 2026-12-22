<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatDate, todayIso } from '$lib/date/range';
		import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import DetailList, { type Detail } from '$mgmt/detail-list/DetailList.svelte';
	import { componentsApi, employeesApi, type Assignment, type Employee, type PayrollComponent, type PayTerms } from '$mgmt/payroll/api';
	import { payTermsLabel } from '$mgmt/payroll/pay-terms';
	import { removeTexts } from '$mgmt/detail-list/managed-texts';
	import { componentKindText, componentText, employeeText as text } from '$mgmt/text';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import { formatPercentOrDash, formatRupiah } from '$lib/format/currency';

	// shortcut: pilihan komponen dibaca dari 100 komponen aktif pertama; tambahkan pencarian bila jumlahnya melewati itu.
	const COMPONENTS_LIMIT = 100;

	let employee = $state<Employee | null>(null);
	let history = $state<PayTerms[]>([]);
	let problem = $state('');
	let busy = $state(false);

	let assignments = $state<Assignment[]>([]);
	let components = $state<PayrollComponent[]>([]);
	// Komponen yang diarsipkan tetap dibutuhkan untuk menamai pemasangan lama, tetapi tidak bisa dipilih lagi.
	let archivedComponents = $state<PayrollComponent[]>([]);
	let ending = $state<Assignment | null>(null);
	let endOn = $state('');
	let endError = $state('');
	let removing = $state(false);
	let removeError = $state('');
	const removal = $derived(removeTexts(employee?.name ?? ''));

	const id = $derived(page.params.id ?? '');
	const componentOf = (componentId: string): PayrollComponent | undefined => [...components, ...archivedComponents].find((component) => component.id === componentId);
	const assignmentValue = (row: Assignment): string => {
		if (row.rate_percent !== null) return format(componentText.ofBase, { percent: formatPercentOrDash(row.rate_percent, 2) });
		const amount = formatRupiah(row.amount ?? '0');
		return componentOf(row.component_id)?.amount_type === 'per_attendance_day' ? format(componentText.perDay, { amount }) : amount;
	};
	const assignmentColumns: Column<Assignment>[] = [
		{ key: 'name', label: componentText.name, value: (row) => componentOf(row.component_id)?.name ?? '', align: 'left' },
		{ key: 'kind', label: componentText.kind, value: (row) => componentKindText[componentOf(row.component_id)?.kind ?? ''] ?? '', align: 'left' },
		{ key: 'period', label: componentText.period, value: (row) => `${formatDate(row.effective_from)} – ${row.effective_until ? formatDate(row.effective_until) : componentText.noEnd}`, align: 'left' },
		{ key: 'value', label: componentText.value, value: assignmentValue, align: 'right' }
	];
	const canManage = $derived(account.permissions.has('payroll.manage'));
	const outlets = $derived(account.me?.outlets ?? []);

	const details = $derived.by((): Detail[] => {
		if (!employee) return [];
		const terms = employee.current_pay_terms;
		return [
			{ label: text.branch, value: outlets.find((outlet) => outlet.id === employee?.outlet_id)?.name ?? '' },
			{ label: text.joinedOn, value: employee.joined_on ? formatDate(employee.joined_on) : '-' },
			...(employee.left_on ? [{ label: text.leftOn, value: formatDate(employee.left_on) }] : []),
			{ label: text.posLinked, value: employee.pos_user_id ? text.posLinkedYes : text.posLinkedNo },
			{ label: text.payTerms, value: terms ? payTermsLabel(terms) : text.notSet, strong: terms !== null, danger: terms === null },
			...(terms ? [{ label: text.overtimeHourly, value: terms.overtime_hourly_amount ? formatRupiah(terms.overtime_hourly_amount) : text.overtimeNone }] : []),
			...(terms?.pay_basis === 'monthly' ? [{ label: text.absenceDaily, value: terms.absence_daily_amount ? formatRupiah(terms.absence_daily_amount) : text.absenceNone }] : [])
		];
	});

	const historyColumns: Column<PayTerms>[] = [
		{ key: 'from', label: text.effectiveFrom, value: (row) => formatDate(row.effective_from), align: 'left' },
		{ key: 'basis', label: text.payTerms, value: (row) => payTermsLabel(row), align: 'left' },
		{ key: 'overtime', label: text.overtimeHourly, value: (row) => (row.overtime_hourly_amount ? formatRupiah(row.overtime_hourly_amount) : '-'), align: 'right' },
		{ key: 'absence', label: text.absenceDaily, value: (row) => (row.absence_daily_amount ? formatRupiah(row.absence_daily_amount) : '-'), align: 'right' }
	];

	async function load(): Promise<void> {
		problem = '';
		try {
			const [found, terms, assigned, active, archived] = await Promise.all([
				employeesApi.get(id),
				employeesApi.payTerms(id),
				componentsApi.assignments(id),
				componentsApi.list(false, null, COMPONENTS_LIMIT),
				componentsApi.list(true, null, COMPONENTS_LIMIT)
			]);
			employee = found;
			history = terms.pay_terms;
			assignments = assigned.components;
			components = active.components;
			archivedComponents = archived.components;
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	async function confirmRemove(): Promise<void> {
		if (!employee) return;
		busy = true;
		removeError = '';
		try {
			await employeesApi.remove(employee.id, employee.etag);
			toast.show(removal.done, 'ok');
			await goto('/penggajian/karyawan', { replaceState: true });
		} catch (error) {
			removeError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	async function confirmEnd(): Promise<void> {
		if (!employee || !ending) return;
		if (!endOn || endOn < ending.effective_from) {
			endError = componentText.untilBeforeFrom;
			return;
		}
		busy = true;
		endError = '';
		try {
			await componentsApi.changeAssignment(employee.id, ending.id, ending.etag, { effective_until: endOn });
			ending = null;
			toast.show(componentText.endSaved, 'ok');
			await load();
		} catch (error) {
			endError = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

<PageHeader title={employee?.name ?? text.title}>
	{#snippet leading()}
		<Button label={text.backToList} icon="arrow-left" variant="tertiary" small compact iconOnly onclick={() => void goto('/penggajian/karyawan')} />
	{/snippet}
	{#snippet actions()}
		{#if employee && canManage}
			<Button label={text.edit} icon="pencil" href={`/penggajian/karyawan/${id}/ubah`} />
			<Button label={text.newPayTerms} icon="cash" variant="primary" href={`/penggajian/karyawan/${id}/syarat-gaji`} />
			<Button label={removal.label} icon="trash" variant="tertiary" onclick={() => ((removeError = ''), (removing = true))} />
		{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !employee}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		{#if !employee.current_pay_terms && !employee.left_on}
			<Banner tone="warning" icon="alert-triangle">{text.noPayTerms}</Banner>
		{/if}
		<Card>
			<CardHeader title={text.details} />
			<div class="mt-4"><DetailList {details} /></div>
		</Card>
		<Card padded={false}>
			<CardHeader title={componentText.assigned} description={componentText.assignedDescription} divided>
				{#snippet actions()}
					{#if canManage}<Button label={componentText.assign} icon="plus" href={`/penggajian/karyawan/${id}/tambah-komponen`} />{/if}
				{/snippet}
			</CardHeader>
			{#if assignments.length === 0}
				<p class="p-4 text-base text-brand-muted">{componentText.noAssigned}</p>
			{:else}
				<DataTable columns={assignmentColumns} rows={assignments} rowKey={(row) => row.id}>
					{#snippet actions(row)}
						{#if canManage && (!row.effective_until || row.effective_until >= todayIso())}
							<Button
								label={componentText.end}
								icon="calendar-off"
								variant="tertiary"
								compact
								onclick={() => {
									ending = row;
									endOn = todayIso() < row.effective_from ? row.effective_from : todayIso();
									endError = '';
								}}
							/>
						{/if}
					{/snippet}
				</DataTable>
			{/if}
		</Card>
		{#if history.length > 0}
			<Card padded={false}>
				<CardHeader title={text.history} description={text.payTermsDescription} divided />
				<DataTable columns={historyColumns} rows={history} rowKey={(row) => row.id} />
			</Card>
		{/if}
	{/if}
</div>

<ConfirmDialog open={ending !== null} title={componentText.endTitle} confirmLabel={componentText.endConfirm} {busy} error={endError} onconfirm={() => void confirmEnd()} oncancel={() => (ending = null)}>
	{#if ending}
		<div class="flex flex-col gap-4">
			<p>{format(componentText.endBody, { name: componentOf(ending.component_id)?.name ?? '' })}</p>
			<TextField label={componentText.endOn} type="date" bind:value={endOn} required />
		</div>
	{/if}
</ConfirmDialog>

<ConfirmDialog open={removing} title={removal.title} confirmLabel={removal.confirm} {busy} error={removeError} onconfirm={() => void confirmRemove()} oncancel={() => (removing = false)}>
	<p>{removal.body}</p>
</ConfirmDialog>
