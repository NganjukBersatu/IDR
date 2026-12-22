<script lang="ts">
	import { goto } from '$app/navigation';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PayableForm from '$mgmt/payables/PayableForm.svelte';
	import { payableText as text } from '$mgmt/text';
</script>

<PayableForm
	onsaved={(saved) => {
		toast.show(text.saved, 'ok');
		void goto(`/tagihan/${saved.id}`, { replaceState: true });
	}}
	onclose={() => void goto('/tagihan')}
/>
