<script lang="ts">
	import { goto } from '$app/navigation';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import AccountForm from '$mgmt/ledger/AccountForm.svelte';
	import { ledgerText as text } from '$mgmt/text';
</script>

<AccountForm
	onsaved={(saved) => {
		toast.show(text.accountSaved, 'ok');
		void goto(`/pembukuan/akun/${saved.id}`, { replaceState: true });
	}}
	onclose={() => void goto('/pembukuan/akun')}
/>
