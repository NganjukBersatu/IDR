<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import AccountForm from '$mgmt/ledger/AccountForm.svelte';
	import { ledgerApi, type AccountDetail } from '$mgmt/ledger/api';
	import { ledgerText as text } from '$mgmt/text';

	let record = $state<AccountDetail | null>(null);
	let problem = $state('');
	const id = $derived(page.params.id ?? '');
	const back = $derived(`/pembukuan/akun/${id}`);

	async function load(): Promise<void> {
		problem = '';
		try {
			record = await ledgerApi.account(id);
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		}
	}

	$effect(() => {
		void id;
		void load();
	});
</script>

{#if problem}
	<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
{:else if record}
	<AccountForm
		account={record}
		onsaved={() => {
			toast.show(text.accountUpdated, 'ok');
			void goto(back, { replaceState: true });
		}}
		onclose={() => void goto(back)}
	/>
{/if}
