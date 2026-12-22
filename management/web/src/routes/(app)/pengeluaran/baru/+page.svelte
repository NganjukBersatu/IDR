<script lang="ts">
	import { goto } from '$app/navigation';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import CancelButton from '$lib/components/button/CancelButton.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import { FormValidation } from '$mgmt/form/form-validation.svelte';
	import FormShell from '$mgmt/form/FormShell.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import FormWide from '$mgmt/form/FormWide.svelte';
	import FormFields from '$mgmt/form/FormFields.svelte';
	import FormPage from '$lib/components/form/FormPage.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { todayIso } from '$lib/date/range';
	import { rupiahDigits } from '$lib/format/currency';
	import { page } from '$app/state';
	import { account } from '$mgmt/account.svelte';
	import CategoryLinks from '$mgmt/form/CategoryLinks.svelte';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import { operatingExpensesApi, type ExpenseChoices, type OperatingExpense } from '$mgmt/operating-expenses/api';
	import { correctionText, operatingExpenseText as text } from '$mgmt/text';

	const outlets = $derived(account.me?.outlets ?? []);
	let choices = $state<ExpenseChoices>({ cash_accounts: [], categories: [] });
	// shortcut: saran dibaca dari halaman pertama pengeluaran terbaru; pindah ke pencarian server bila riwayatnya melewati itu.
	const SUGGESTION_LIMIT = 4;
	let recent = $state<OperatingExpense[]>([]);
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	let outletId = $state(saved.outletId ?? ledgerFilter.range.outlet_id ?? (account.me?.outlets.length === 1 ? account.me.outlets[0]!.id : ''));
	let spentOn = $state(saved.spentOn ?? todayIso());
	let description = $state(saved.description ?? '');
	let categoryId = $state(saved.categoryId ?? '');
	let cashAccountId = $state(saved.cashAccountId ?? '');
	let amount = $state(saved.amount ?? '');
	const errors = new FormValidation(findProblems);
	const categoryName = (id: string | null): string => choices.categories.find((item) => item.id === id)?.name ?? '';
	// Hanya tawaran: keterangan yang pernah dicatat dan cocok dengan ketikan; tidak mengisi apa pun sendiri.
	const suggestions = $derived.by(() => {
		const typed = description.trim().toLowerCase();
		if (!typed) return [];
		const seen = new Set<string>();
		return recent
			.filter((row) => {
				const key = row.description.trim().toLowerCase();
				if (row.voided || key === typed || !key.includes(typed) || seen.has(key)) return false;
				seen.add(key);
				return true;
			})
			.slice(0, SUGGESTION_LIMIT);
	});

	function pick(row: OperatingExpense): void {
		description = row.description;
		categoryId = row.category_id ?? '';
	}
	let problem = $state('');
	let busy = $state(false);
	const idempotencyKey = crypto.randomUUID();

	function findProblems(): Record<string, string> {
		const digits = Number(rupiahDigits(amount) || '0');
		const found: Record<string, string> = {};
		if (!outletId) found.outlet_id = text.chooseBranch;
		if (!cashAccountId) found.cash_account_id = text.chooseCashAccount;
		if (!spentOn) found.spent_on = text.dateRequired;
		if (digits <= 0) found.amount = text.amountRequired;
		if (!description.trim()) found.description = text.memoRequired;
		return found;
	}

	async function save(): Promise<void> {
		if (!errors.submit()) return;
		const digits = Number(rupiahDigits(amount) || '0');
		busy = true;
		problem = '';
		try {
			await operatingExpensesApi.create({ outlet_id: outletId, cash_account_id: cashAccountId, category_id: categoryId || null, spent_on: spentOn, amount: String(digits), description: description.trim(), replaces_id: replacesId }, idempotencyKey);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			void goto('/pengeluaran', { replaceState: true });
		} catch (error) {
			const fields = error instanceof ApiError ? error.fieldErrors : {};
			if (Object.keys(fields).length > 0) errors.reject(fields);
			else problem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		// Riwayat hanya pelengkap; gagal dimuat tidak mengganggu pengisian.
		operatingExpensesApi
			.list(null, null)
			.then((page) => (recent = page.expenses))
			.catch(() => undefined);
		operatingExpensesApi
			.choices()
			.then((options) => (choices = options))
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});
</script>

<FormShell {busy} onsubmit={() => void save()}>
<FormPage wide title={text.addTitle} {busy} onclose={() => void goto('/pengeluaran')}>
	{#if problem}<div class="pb-4"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	{#if replacesId}<div class="pb-4"><Banner tone="info" icon="info-circle">{correctionText.notice}</Banner></div>{/if}
	<FormFields>
		<TextField label={text.date} type="date" bind:value={spentOn} max={todayIso()} error={errors.get('spent_on')} required />
		<SelectField label={text.branch} bind:value={outletId} options={[{ value: '', label: text.chooseBranch }, ...outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))]} error={errors.get('outlet_id')} required />
		<FormWide><TextField label={text.memo} bind:value={description} hint={text.memoHint} error={errors.get('description')} maxlength={200} required /></FormWide>
		{#if suggestions.length > 0}
			<div class="flex flex-wrap items-center gap-2">
				<span class="text-xs text-brand-muted">{text.previouslyRecorded}</span>
				{#each suggestions as row (row.id)}
					<Button label={row.category_id ? `${row.description} · ${categoryName(row.category_id)}` : row.description} variant="tertiary" small compact onclick={() => pick(row)} />
				{/each}
			</div>
		{/if}
		<SelectField label={text.category} bind:value={categoryId} options={[{ value: '', label: text.otherExpense }, ...choices.categories.map((item) => ({ value: item.id, label: item.name }))]} hint={text.categoryHint} error={errors.get('category_id')} />
		<FormWide><CategoryLinks draft={() => ({ outletId, spentOn, description, categoryId, cashAccountId, amount, ...(replacesId ? { [replacesKey]: replacesId } : {}) })} /></FormWide>
		<SelectField label={text.cashAccount} bind:value={cashAccountId} options={[{ value: '', label: text.chooseCashAccount }, ...choices.cash_accounts.map((item) => ({ value: item.id, label: item.name }))]} error={errors.get('cash_account_id')} required />
		<MoneyField label={text.amount} bind:value={amount} error={errors.get('amount')} required />
	</FormFields>
	{#snippet footer()}
		<SaveButton label={text.save} {busy} onclick={() => void save()} />
		<CancelButton disabled={busy} onclick={() => void goto('/pengeluaran')} />
	{/snippet}
</FormPage>
</FormShell>
