<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import { pageOf } from '$lib/components/pager/page-of';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { ledgerApi, type PaymentMethods } from '$mgmt/ledger/api';
	import ListCard from '$mgmt/list/ListCard.svelte';
	import { ledgerText as text, listTitles } from '$mgmt/text';

	let data = $state<PaymentMethods | null>(null);
	let loading = $state(true);
	let problem = $state('');
	let saving = $state<string | null>(null);
	let page = $state(1);

	const canManage = $derived(account.permissions.has('ledger.accounts'));
	const shown = $derived(pageOf(data?.methods ?? [], page));
	const options = $derived((data?.cash_accounts ?? []).map((item) => ({ value: item.id, label: item.name })));

	async function load(): Promise<void> {
		loading = true;
		problem = '';
		try {
			data = await ledgerApi.paymentMethods();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		} finally {
			loading = false;
		}
	}

	async function choose(methodId: string, label: string, accountId: string | null): Promise<void> {
		saving = methodId;
		try {
			await ledgerApi.chooseDestination(methodId, accountId);
			toast.show(format(text.destinationSaved, { method: label }), 'ok');
			await load();
		} catch (error) {
			toast.show(userMessage(error), 'error');
		} finally {
			saving = null;
		}
	}

	$effect(() => {
		void load();
	});
</script>

<PageHeader title={text.paymentMethods} description={text.paymentMethodsDescription}>
	{#snippet actions()}
		{#if canManage}<Button label={text.newCashAccount} icon="plus" variant="primary" href="/pembukuan/metode-bayar/baru" />{/if}
	{/snippet}
</PageHeader>

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loading && (data?.methods.length ?? 0) === 0}
		<Card><p class="text-sm text-brand-muted">{text.noMethods}</p></Card>
	{:else}
		<ListCard title={listTitles.paymentMethods}>
			<ul class="divide-y divide-brand-tint" aria-busy={loading}>
				{#each shown.rows as method (method.id)}
					<li class="grid gap-3 px-4 py-3 tablet:grid-cols-[1fr_16rem] tablet:items-end">
						<span class="min-w-0">
							<span class="block text-base font-semibold">{method.label}</span>
							<span class="block text-sm text-brand-muted">{method.outlet_name}</span>
							{#if !method.chosen}<span class="mt-1 inline-block"><Badge>{text.defaultDestination}</Badge></span>{/if}
						</span>
						<span class="flex flex-col gap-2">
							<SelectField
								label={text.destination}
								value={method.account_id}
								{options}
								disabled={!canManage || saving === method.id}
								onchange={(value) => void choose(method.id, method.label, value)}
							/>
							{#if canManage && method.chosen}
								<Button label={text.backToDefault} small variant="tertiary" disabled={saving === method.id} onclick={() => void choose(method.id, method.label, null)} />
							{/if}
						</span>
					</li>
				{/each}
			</ul>
			{#if data && data.methods.length > 0}
				<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
					<Pager page={shown.page} total={data.methods.length} unit="metode" onchange={(next) => (page = next)} />
				</div>
			{/if}
		</ListCard>
	{/if}
</div>
