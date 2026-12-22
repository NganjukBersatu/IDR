<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { account } from './account.svelte';
	import { managementText as text } from './text';

	let { mobile }: { mobile: boolean } = $props();

	let open = $state(false);
	let busy = $state(false);
	let problem = $state('');

	async function choose(businessId: string): Promise<void> {
		if (businessId === account.business?.id) {
			open = false;
			return;
		}
		busy = true;
		problem = '';
		try {
			await account.switchTo(businessId);
			open = false;
		} catch (error) {
			problem = userMessage(error, text.switchFailed);
			toast.show(problem, 'error');
		} finally {
			busy = false;
		}
	}
</script>

<button
	type="button"
	onclick={() => (open = true)}
	class="flex w-full items-center gap-3 rounded-lg border border-brand-tint bg-brand-surface px-3 text-left transition-colors hover:bg-brand-tint {mobile ? 'py-2.5' : 'py-2'}"
	aria-haspopup="dialog"
>
	<i class="ti ti-building-store text-xl text-brand-muted" aria-hidden="true"></i>
	<span class="min-w-0 flex-1">
		<span class="block text-xs font-semibold text-brand-muted">{text.currentBusiness}</span>
		<span class="block truncate text-sm font-semibold text-brand-ink">{account.business?.name ?? text.chooseBusiness}</span>
	</span>
	<i class="ti ti-selector text-brand-muted" aria-hidden="true"></i>
</button>

<Modal {open} title={text.chooseBusiness} size="sm" {busy} onclose={() => (open = false)}>
	{#if problem}<div class="mb-3"><Banner tone="danger" icon="alert-triangle">{problem}</Banner></div>{/if}
	<ul class="flex flex-col gap-1">
		{#each account.me?.businesses ?? [] as business (business.id)}
			{@const current = business.id === account.business?.id}
			<li>
				<button
					type="button"
					disabled={busy}
					onclick={() => void choose(business.id)}
					class="flex w-full items-center justify-between gap-3 rounded-md px-3 py-2.5 text-left text-base transition-colors disabled:opacity-60 {current ? 'bg-nav-active font-semibold text-nav-active-text' : 'text-brand-ink hover:bg-brand-tint'}"
					aria-current={current ? 'true' : undefined}
				>
					<span class="truncate">{business.name}</span>
					{#if current}<i class="ti ti-check" aria-hidden="true"></i>{/if}
				</button>
			</li>
		{/each}
	</ul>
</Modal>
