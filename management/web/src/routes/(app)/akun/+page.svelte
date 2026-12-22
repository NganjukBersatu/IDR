<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import { account } from '$mgmt/account.svelte';
	import { managementText as text } from '$mgmt/text';

	let switching = $state<string | null>(null);

	async function open(businessId: string): Promise<void> {
		switching = businessId;
		try {
			await account.switchTo(businessId);
		} catch (error) {
			toast.show(userMessage(error, text.switchFailed), 'error');
		} finally {
			switching = null;
		}
	}
</script>

<PageHeader title={text.profile} description={text.accountDescription} />

<div class="mt-6 flex flex-col gap-6">
	<Card>
		<dl class="grid gap-4 tablet:grid-cols-2">
			<div>
				<dt class="text-xs font-semibold text-brand-muted">{text.accountName}</dt>
				<dd class="mt-1 text-base font-semibold">{account.me?.display_name}</dd>
			</div>
			<div>
				<dt class="text-xs font-semibold text-brand-muted">{text.accountSource}</dt>
				<dd class="mt-1 text-base">{text.accountSourceValue}</dd>
			</div>
		</dl>
	</Card>
	<Card>
		<CardHeader title={text.businesses} description={text.businessesDescription} />
		<ul class="mt-4 divide-y divide-brand-tint">
			{#each account.me?.businesses ?? [] as business (business.id)}
				<li class="flex items-center justify-between gap-3 py-3">
					<span class="min-w-0 truncate text-base font-semibold" title={business.name}>{business.name}</span>
					{#if business.id === account.business?.id}
						<Badge tone="success">{text.openedBusiness}</Badge>
					{:else}
						<Button label={text.openBusiness} small loading={switching === business.id} disabled={switching !== null} onclick={() => void open(business.id)} />
					{/if}
				</li>
			{/each}
		</ul>
	</Card>
</div>
