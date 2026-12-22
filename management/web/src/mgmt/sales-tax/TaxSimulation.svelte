<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import MoneyField from '$lib/components/form/MoneyField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import DataTable from '$mgmt/list/PagedTable.svelte';
	import type { Column } from '$lib/components/table/types';
	import { formatPercentOrDash, formatRupiah, formatRupiahOrDash, rupiahDigits } from '$lib/format/currency';
	import { format } from '$lib/text/format';
	import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
	import { salesTaxApi, type TaxScenario, type TaxSimulation } from '$mgmt/sales-tax/api';
	import { taxSimulationText as text } from '$mgmt/text';

	const DELAY_MS = 500;
	const MAX_RATES = 5;
	const RATE_PATTERN = /^\d{1,3}([.,]\d{1,2})?$/;

	let sales = $state('');
	let price = $state('');
	let rateInputs = $state<string[]>(['']);
	let data = $state<TaxSimulation | null>(null);
	let problem = $state('');
	let request = 0;

	const rateValid = (value: string): boolean => RATE_PATTERN.test(value.trim()) && Number(value.trim().replace(',', '.')) <= 100;
	const rates = $derived(rateInputs.map((value) => value.trim()).filter((value) => value !== '' && rateValid(value)).map((value) => value.replace(',', '.')));
	const hasPrice = $derived(Number(rupiahDigits(price) || '0') > 0);

	const columns = $derived.by((): Column<TaxScenario>[] => {
		const base: Column<TaxScenario>[] = [
			{ key: 'rate', label: text.rateColumn, value: (row) => `${formatPercentOrDash(row.percent)}${row.is_current ? ` (${text.currentRate.toLowerCase()})` : ''}`, align: 'left' },
			{ key: 'monthly', label: text.monthly, value: (row) => formatRupiahOrDash(row.monthly_tax), align: 'right' },
			{ key: 'yearly', label: text.yearly, value: (row) => formatRupiahOrDash(row.yearly_tax), align: 'right' },
			{ key: 'difference', label: format(text.difference, { percent: formatPercentOrDash(data?.comparison_percent ?? null) }), value: (row) => formatRupiahOrDash(row.monthly_difference), align: 'right' },
			{ key: 'reduction', label: text.absorbedReduction, value: (row) => formatRupiahOrDash(row.absorbed_reduction), align: 'right' }
		];
		if (!hasPrice) return base;
		return [
			...base,
			{ key: 'final', label: text.finalPrice, value: (row) => formatRupiahOrDash(row.final_prices[0] ?? null), align: 'right' },
			{ key: 'net', label: text.absorbedPrice, value: (row) => formatRupiahOrDash(row.absorbed_net_prices[0] ?? null), align: 'right' }
		];
	});

	async function load(): Promise<void> {
		const mine = ++request;
		problem = '';
		try {
			const result = await salesTaxApi.simulation({ outletId: ledgerFilter.range.outlet_id, monthlySales: rupiahDigits(sales), rates, menuPrices: hasPrice ? [rupiahDigits(price)] : [] });
			if (mine === request) data = result;
		} catch (error) {
			if (mine === request) problem = userMessage(error, text.loadFailed);
		}
	}

	// Dikirim setelah berhenti mengetik supaya server tidak dipanggil di setiap ketukan.
	$effect(() => {
		void sales;
		void price;
		void rates;
		void ledgerFilter.range.outlet_id;
		const timer = setTimeout(() => void load(), DELAY_MS);
		return () => clearTimeout(timer);
	});
</script>

<Card padded={false}>
	<CardHeader title={text.title} description={text.description} divided />
	<div class="flex flex-col gap-4 p-4">
		<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
			<MoneyField label={text.sales} bind:value={sales} hint={text.salesHint} />
			<MoneyField label={text.price} bind:value={price} hint={text.priceHint} />
		</div>
		<div class="flex flex-col gap-3 tablet:max-w-sm">
			{#each rateInputs as _, index (index)}
				<div class="flex items-end gap-2">
					<div class="grow"><TextField label={text.rate} bind:value={rateInputs[index]!} hint={index === 0 ? text.rateHint : undefined} error={rateInputs[index]!.trim() === '' || rateValid(rateInputs[index]!) ? undefined : text.rateInvalid} maxlength={6} /></div>
					{#if rateInputs.length > 1}<Button label={text.removeRate} icon="trash" variant="tertiary" onclick={() => (rateInputs = rateInputs.filter((_, at) => at !== index))} />{/if}
				</div>
			{/each}
			{#if rateInputs.length < MAX_RATES}
				<div><Button label={text.addRate} icon="plus" onclick={() => (rateInputs = [...rateInputs, ''])} /></div>
			{/if}
		</div>
		{#if problem}
			<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
		{:else if data}
			{#if data.sales === null}
				<Banner tone="info" icon="info-circle">{text.salesMissing}</Banner>
			{:else}
				<p class="text-sm text-brand-muted">{format(rupiahDigits(sales) ? text.salesTyped : text.salesFromHistory, { amount: formatRupiah(data.sales), months: String(data.history_months) })}</p>
			{/if}
			{#if data.current_percent !== null}
				<p class="text-sm text-brand-muted">{format(text.currentRateNote, { percent: formatPercentOrDash(data.current_percent) })}</p>
			{/if}
			{#if data.scenarios.length === 0}
				<p class="text-sm text-brand-muted">{text.noRates}</p>
			{:else if data.sales !== null}
				<DataTable {columns} rows={data.scenarios} rowKey={(row) => row.percent} />
				<p class="text-sm text-brand-muted">{text.yearlyNote}</p>
				<div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
					<div><p class="text-sm font-semibold">{text.raisePriceTitle}</p><p class="mt-1 text-sm text-brand-muted">{text.raisePriceBody}</p></div>
					<div><p class="text-sm font-semibold">{text.absorbTitle}</p><p class="mt-1 text-sm text-brand-muted">{text.absorbBody}</p></div>
				</div>
			{/if}
		{/if}
	</div>
</Card>
