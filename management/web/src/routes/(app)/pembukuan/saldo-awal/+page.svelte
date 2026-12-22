<script lang="ts">
	import { page } from '$app/state';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import SaveButton from '$lib/components/button/SaveButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { formatRupiah, rupiahDigits } from '$lib/format/currency';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type Account } from '$mgmt/ledger/api';
	import { openingBalancesApi, type OpeningBalances } from '$mgmt/opening-balances/api';
	import { accountKindText, openingBalanceText as text } from '$mgmt/text';

	const KINDS = ['asset', 'liability', 'equity'];
	const COUNTER_KEY = 'owner_capital';
	// Akun kontra aset yang saldo normalnya di kredit.
	const CREDIT_ASSET_KEY = 'accumulated_depreciation';

	let accounts = $state<Account[]>([]);
	let saved = $state<OpeningBalances | null>(null);
	let amounts = $state<Record<string, string>>({});
	let openingOn = $state('');
	let outletId = $state('');
	let loading = $state(true);
	let problem = $state('');
	let saveProblem = $state('');
	let busy = $state(false);
	let request = 0;

	const outlets = $derived(account.me?.outlets ?? []);
	const editable = $derived(account.permissions.has('ledger.record') && account.me?.all_outlets === true);
	const usable = $derived(accounts.filter((item) => !item.archived && KINDS.includes(item.kind) && item.system_key !== COUNTER_KEY));
	const groups = $derived(KINDS.map((kind) => ({ kind, rows: usable.filter((item) => item.kind === kind) })).filter((group) => group.rows.length > 0));
	const keyOf = (accountId: string): string => `${outletId}:${accountId}`;
	const amountOf = (accountId: string): number => Number(rupiahDigits(amounts[keyOf(accountId)] ?? '') || '0');
	const sumOf = (pick: (item: Account) => boolean): number => usable.filter(pick).reduce((total, item) => total + amountOf(item.id), 0);
	const debitSide = (item: Account): boolean => item.kind === 'asset' && item.system_key !== CREDIT_ASSET_KEY;
	const debits = $derived(sumOf(debitSide));
	const credits = $derived(sumOf((item) => !debitSide(item)));

	async function load(): Promise<void> {
		const mine = ++request;
		loading = true;
		problem = '';
		try {
			const [list, current] = await Promise.all([ledgerApi.accounts(), openingBalancesApi.get()]);
			if (mine !== request) return;
			accounts = list;
			saved = current;
			openingOn = current.opening_on ?? '';
			// Setiap kotak punya nilai awal teks kosong, karena bind tidak menerima undefined.
			const blank = outlets.flatMap((outlet) => list.map((item) => [`${outlet.id}:${item.id}`, ''] as const));
			const filled = current.lines.map((line) => [`${line.outlet_id}:${line.account_id}`, String(Number(line.amount))] as const);
			amounts = Object.fromEntries([...blank, ...filled]);
			if (!outlets.some((outlet) => outlet.id === outletId)) {
				const requested = page.url.searchParams.get('cabang') || ledgerFilter.outletId;
				outletId = outlets.find((outlet) => outlet.id === requested)?.id ?? outlets[0]?.id ?? '';
			}
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		} finally {
			if (mine === request) loading = false;
		}
	}

	async function save(): Promise<void> {
		if (!saved) return;
		if (!saved.date_follows_cashier && !openingOn) {
			saveProblem = text.openingDateRequired;
			return;
		}
		const lines = Object.entries(amounts)
			.map(([key, value]) => ({ key, amount: Number(rupiahDigits(value) || '0') }))
			.filter((entry) => entry.amount > 0)
			.map((entry) => {
				const [outlet, accountId] = entry.key.split(':');
				return { outlet_id: outlet ?? '', account_id: accountId ?? '', amount: String(entry.amount) };
			});
		busy = true;
		saveProblem = '';
		try {
			saved = await openingBalancesApi.save({ opening_on: saved.date_follows_cashier ? null : openingOn, lines }, saved.etag);
			toast.show(text.saved, 'ok');
		} catch (error) {
			saveProblem = userMessage(error);
		} finally {
			busy = false;
		}
	}

	$effect(() => {
		void load();
	});
</script>

<PageHeader title={text.title} description={text.description} />

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if loading || !saved}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		{#if !editable}
			<Banner tone="info" icon="info-circle">{text.readOnly}</Banner>
		{/if}
		<Banner tone="info" icon="info-circle">{text.cashierHint}</Banner>
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			{#if saved.date_follows_cashier}
				<TextField label={text.openingDate} type="date" value={openingOn} hint={text.openingDateFollows} disabled />
			{:else}
				<TextField label={text.openingDate} type="date" bind:value={openingOn} disabled={!editable} />
			{/if}
			{#if outlets.length > 1}
				<SelectField label={text.branch} bind:value={outletId} options={outlets.map((outlet) => ({ value: outlet.id, label: outlet.name }))} />
			{/if}
		</div>
		{#each groups as group (group.kind)}
			<Card>
				<h2 class="text-base font-semibold">{accountKindText[group.kind] ?? group.kind}</h2>
				<div class="mt-3 flex flex-col gap-3">
					{#each group.rows as item (item.id)}
						<MoneyField label={`${item.code} ${item.name}`} bind:value={amounts[keyOf(item.id)]} disabled={!editable} />
					{/each}
				</div>
			</Card>
		{/each}
		<Card>
			<dl class="flex flex-col gap-2 text-base">
				<div class="flex justify-between"><dt>{text.total}</dt><dd class="tabular-nums">{formatRupiah(String(debits))}</dd></div>
				<div class="flex justify-between"><dt>{text.totalLiabilitiesEquity}</dt><dd class="tabular-nums">{formatRupiah(String(credits))}</dd></div>
				<div class="flex justify-between border-t border-brand-line pt-2 font-semibold"><dt>{text.difference}</dt><dd class="tabular-nums">{formatRupiah(String(debits - credits))}</dd></div>
			</dl>
		</Card>
		{#if saveProblem}
			<Banner tone="danger" icon="alert-triangle">{saveProblem}</Banner>
		{/if}
		{#if editable}
			<div><SaveButton label={text.save} {busy} onclick={() => void save()} /></div>
		{/if}
	{/if}
</div>
