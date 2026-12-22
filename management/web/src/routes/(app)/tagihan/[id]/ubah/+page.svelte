<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { payablesApi, type Payable } from '$mgmt/payables/api';
	import PayableForm from '$mgmt/payables/PayableForm.svelte';
	import { payableText as text } from '$mgmt/text';

	let payable = $state<Payable | null>(null);
	let problem = $state('');

	async function load(): Promise<void> {
		problem = '';
		try {
			payable = await payablesApi.get(page.params.id ?? '');
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	$effect(() => {
		void load();
	});
</script>

{#if problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if payable}
	<PayableForm
		{payable}
		onsaved={(saved) => {
			toast.show(text.saved, 'ok');
			void goto(`/tagihan/${saved.id}`, { replaceState: true });
		}}
		onclose={() => void goto(`/tagihan/${page.params.id}`)}
	/>
{:else}
	<Card><SkeletonList rows={6} /></Card>
{/if}
