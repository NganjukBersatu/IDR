<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import IconButton from '$lib/components/button/IconButton.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import { todayIso } from '$lib/date/range';
	import { formatRupiah } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type Account } from '$mgmt/ledger/api';
	import { replacesKey, resumeFlag, takeDraft } from '$mgmt/form/form-draft';
	import { correctionText, ledgerText as text } from '$mgmt/text';

	type Line = { key: number; accountId: string; debit: string; credit: string };
	const MIN_LINES = 2;
	const MAX_LINES = 100;

	let accounts = $state<Account[]>([]);
	const saved = takeDraft(page.url.pathname, page.url.searchParams.has(resumeFlag));
	const replacesId = saved[replacesKey];
	// Baris jurnal yang diperbaiki dibawa sebagai teks JSON berisi [akun, debit, kredit] buatan halaman rincian jurnal.
	const savedLines: [string, string, string][] = saved.lines ? JSON.parse(saved.lines) : [['', '', ''], ['', '', '']];
	let entryDate = $state(saved.entryDate ?? todayIso());
	let memo = $state(saved.memo ?? '');
	let outletId = $state(saved.outletId ?? '');
	let lines = $state<Line[]>(savedLines.map(([accountId, debit, credit], index) => ({ key: index + 1, accountId, debit: debit === '0' ? '' : debit, credit: credit === '0' ? '' : credit })));
	let nextKey = savedLines.length + 1;
	let saving = $state(false);
	let problem = $state('');
	let memoError = $state('');
	// Satu kunci untuk satu niat menyimpan: kiriman ulang setelah koneksi putus tidak mencatat jurnal dua kali.
	let idempotencyKey = crypto.randomUUID();

	const options = $derived(accounts.map((item) => ({ value: item.id, label: `${item.code} · ${item.name}` })));
	const branches = $derived([
		...(account.me?.all_outlets ? [{ value: '', label: text.allBranches }] : []),
		...(account.me?.outlets ?? []).map((outlet) => ({ value: outlet.id, label: outlet.name }))
	]);
	const totalDebit = $derived(lines.reduce((sum, line) => sum + Number(line.debit || 0), 0));
	const totalCredit = $derived(lines.reduce((sum, line) => sum + Number(line.credit || 0), 0));

	$effect(() => {
		ledgerApi
			.accounts()
			.then((list) => (accounts = list.filter((item) => !item.archived)))
			.catch((error: unknown) => (problem = userMessage(error, text.loadFailed)));
	});

	$effect(() => {
		const first = account.me && !account.me.all_outlets ? account.me.outlets[0] : undefined;
		if (first && !account.me?.outlets.some((outlet) => outlet.id === outletId)) outletId = first.id;
	});

	function addLine(): void {
		if (lines.length < MAX_LINES) lines = [...lines, { key: nextKey++, accountId: '', debit: '', credit: '' }];
	}

	function removeLine(key: number): void {
		if (lines.length > MIN_LINES) lines = lines.filter((line) => line.key !== key);
	}

	function check(): string {
		for (const line of lines) {
			const debit = Number(line.debit || 0);
			const credit = Number(line.credit || 0);
			if (!line.accountId || (debit === 0 && credit === 0)) return text.lineIncomplete;
			if (debit > 0 && credit > 0) return text.lineBothSides;
		}
		if (totalDebit !== totalCredit) return format(text.unbalanced, { difference: formatRupiah(Math.abs(totalDebit - totalCredit)) });
		return '';
	}

	async function save(): Promise<void> {
		memoError = memo.trim() ? '' : text.memoRequired;
		problem = check();
		if (memoError || problem) return;
		saving = true;
		try {
			await ledgerApi.record(
				{
					entry_date: entryDate,
					memo: memo.trim(),
					outlet_id: outletId || null,
					lines: lines.map((line) => ({ account_id: line.accountId, debit: line.debit || '0', credit: line.credit || '0' })),
					replaces_id: replacesId
				},
				idempotencyKey
			);
			toast.show(replacesId ? correctionText.saved : text.saved, 'ok');
			idempotencyKey = crypto.randomUUID();
			await goto('/pembukuan/jurnal');
		} catch (error) {
			problem = userMessage(error);
		} finally {
			saving = false;
		}
	}
</script>

<PageHeader title={text.record} description={text.recordDescription} />

<div class="mt-6 flex flex-col gap-6">
	{#if replacesId}<Banner tone="info" icon="info-circle">{correctionText.notice}</Banner>{/if}
	<Card>
		<div class="grid gap-4 tablet:grid-cols-2">
			<TextField label={text.date} type="date" bind:value={entryDate} required />
			<SelectField label={text.branch} bind:value={outletId} options={branches} />
		</div>
		<div class="mt-4"><TextField label={text.memo} bind:value={memo} hint={text.memoHint} error={memoError} maxlength={500} required /></div>
	</Card>
	<Card>
		<div class="flex flex-col gap-4">
			{#each lines as line, index (line.key)}
				<div class="grid items-end gap-3 tablet:grid-cols-[1fr_10rem_10rem_auto]">
					<SelectField label={format(text.line, { number: index + 1 })} bind:value={line.accountId} {options} empty={text.chooseAccount} />
					<MoneyField label={text.debit} bind:value={line.debit} />
					<MoneyField label={text.credit} bind:value={line.credit} />
					<IconButton icon="trash" label={text.removeLine} disabled={lines.length <= MIN_LINES} onclick={() => removeLine(line.key)} />
				</div>
			{/each}
			<div><Button label={text.addLine} icon="plus" variant="tertiary" onclick={addLine} /></div>
			<div class="flex flex-wrap justify-end gap-x-8 border-t border-brand-tint pt-3 text-sm font-semibold tabular-nums">
				<span>{format(text.totalDebit, { amount: formatRupiah(totalDebit) })}</span>
				<span>{format(text.totalCredit, { amount: formatRupiah(totalCredit) })}</span>
			</div>
		</div>
	</Card>
	{#if problem}<Banner tone="danger" icon="alert-triangle">{problem}</Banner>{/if}
	<div><Button label={saving ? text.saving : text.save} icon="device-floppy" variant="primary" loading={saving} onclick={() => void save()} /></div>
</div>
