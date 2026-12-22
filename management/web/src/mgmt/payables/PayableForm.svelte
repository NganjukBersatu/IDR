<script lang="ts">
	import { untrack } from 'svelte';
	import { page } from '$app/state';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import CategoryLinks from '$mgmt/form/CategoryLinks.svelte';
	import { resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { todayIso } from '$lib/date/range';
	import { rupiahDigits, rupiahInput } from '$lib/format/currency';
	import { account } from '../account.svelte';
	import { ledgerFilter } from '../ledger/filter.svelte';
	import { payableKindText, payableText as text } from '../text';
	import { expenseCategoriesApi, payablesApi, suppliersApi, type ExpenseCategory, type ItemKind, type Payable, type PayableKind, type Supplier } from './api';

	// shortcut: pilihan pemasok dan kategori dibaca dari 100 baris pertama; ganti dengan kotak pilih berpencarian bila jumlahnya melewati itu.
	const CHOICES_LIMIT = 100;
	const KINDS: PayableKind[] = ['bill', 'purchase'];

	let { payable = null, onsaved, onclose }: { payable?: Payable | null; onsaved: (saved: Payable) => void; onclose: () => void } = $props();

	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	// Isian hanya diisi sekali dari tagihan yang dibuka; perubahan prop sesudahnya tidak menimpa ketikan pengguna.
	const initial = untrack(() => payable);
	const editing = initial !== null;
	const outlets = $derived(account.me?.outlets ?? []);
	let kind = $state<PayableKind>((saved.kind as PayableKind | undefined) ?? initial?.kind ?? 'bill');
	let itemKind = $state<ItemKind>((saved.itemKind as ItemKind | undefined) ?? initial?.item_kind ?? 'non_stock');
	let outletId = $state(saved.outletId ?? initial?.outlet_id ?? (ledgerFilter.outletId || (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : '')));
	let supplierId = $state(saved.supplierId ?? initial?.supplier_id ?? '');
	let categoryId = $state(saved.categoryId ?? initial?.category_id ?? '');
	let documentDate = $state(saved.documentDate ?? initial?.document_date ?? todayIso());
	let dueDate = $state(saved.dueDate ?? initial?.due_date ?? '');
	let amount = $state(saved.amount ?? (initial ? rupiahInput(initial.amount) : ''));
	let memo = $state(saved.memo ?? initial?.description ?? '');
	let reference = $state(saved.reference ?? initial?.reference ?? '');

	let suppliers = $state<Supplier[]>([]);
	let categories = $state<ExpenseCategory[]>([]);
	const errors = new FormValidation(findProblems);
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	const stock = $derived(kind === 'purchase' && itemKind === 'stock');
	const supplierOptions = $derived([
		{ value: '', label: text.noSupplier },
		...suppliers.filter((supplier) => supplier.outlet_id === null || supplier.outlet_id === outletId).map((supplier) => ({ value: supplier.id, label: supplier.name }))
	]);
	const categoryOptions = $derived([{ value: '', label: text.otherExpense }, ...categories.map((category) => ({ value: category.id, label: category.name }))]);

	function findProblems(): Record<string, string> {
		const found: Record<string, string> = {};
		if (!outletId) found.outlet_id = text.chooseBranch;
		if (!memo.trim()) found.description = text.memoRequired;
		if (!documentDate) found.document_date = text.dateRequired;
		if (dueDate && documentDate && dueDate < documentDate) found.due_date = text.dueBeforeDocument;
		if (Number(rupiahDigits(amount) || '0') <= 0) found.amount = text.amountRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		busy = true;
		problem = '';
		const shared = {
			supplier_id: supplierId || null,
			category_id: stock ? null : categoryId || null,
			document_date: documentDate,
			due_date: dueDate || null,
			amount: rupiahDigits(amount),
			description: memo.trim(),
			reference: reference.trim() || null
		};
		try {
			const saved = payable
				? await payablesApi.update(payable.id, payable.etag, shared)
				: await payablesApi.create({ ...shared, kind, item_kind: kind === 'purchase' ? itemKind : 'non_stock', outlet_id: outletId }, idempotencyKey);
			onsaved(saved);
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	async function loadChoices(): Promise<void> {
		try {
			const [supplierPage, categoryPage] = await Promise.all([suppliersApi.list(false, null, CHOICES_LIMIT), expenseCategoriesApi.list(null, CHOICES_LIMIT)]);
			suppliers = supplierPage.suppliers;
			categories = categoryPage.categories;
		} catch (error) {
			problem = userMessage(error);
		}
	}

	$effect(() => {
		void loadChoices();
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={editing ? text.editPayable : text.newPayable} description={editing ? text.editDescription : text.newDescription} {busy} {onclose}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<FormFields title={text.documentSection}>
		{#if !editing}
			<SelectField label={text.kind} bind:value={kind} options={KINDS.map((value) => ({ value, label: payableKindText[value] ?? value }))} required />
			{#if kind === 'purchase'}
				<SelectField
					label={text.itemKind}
					bind:value={itemKind}
					options={[
						{ value: 'non_stock', label: text.itemNonStock },
						{ value: 'stock', label: text.itemStock }
					]}
					hint={itemKind === 'stock' ? text.itemStockHint : undefined}
					required
				/>
			{/if}
			<SelectField label={text.branch} bind:value={outletId} options={outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))} error={errors.get('outlet_id')} required />
		{/if}
		<FormWide><TextField label={text.memo} bind:value={memo} hint={text.memoHint} error={errors.get('description')} maxlength={200} required /></FormWide>
		<SelectField label={text.supplier} bind:value={supplierId} options={supplierOptions} error={errors.get('supplier_id')} />
		{#if !stock}
			<SelectField label={text.category} bind:value={categoryId} options={categoryOptions} error={errors.get('category_id')} />
			<FormWide><CategoryLinks draft={() => ({ kind, itemKind, outletId, supplierId, categoryId, documentDate, dueDate, memo, reference, amount })} /></FormWide>
		{/if}
		<FormWide><TextField label={text.reference} bind:value={reference} hint={text.referenceHint} error={errors.get('reference')} maxlength={60} /></FormWide>
	</FormFields>
	<FormFields title={text.amountSection}>
		<MoneyField label={text.amount} bind:value={amount} error={errors.get('amount')} required />
		<TextField label={text.documentDate} type="date" bind:value={documentDate} max={todayIso()} error={errors.get('document_date')} required />
		<TextField label={text.dueDate} type="date" bind:value={dueDate} error={errors.get('due_date')} />
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={onclose} />
	{/snippet}
</FormPage>
</FormShell>
