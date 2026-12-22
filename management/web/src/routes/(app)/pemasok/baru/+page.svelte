<script lang="ts">
	import { goto } from '$app/navigation';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import SupplierForm from '$mgmt/payables/SupplierForm.svelte';
	import { supplierText as text } from '$mgmt/text';
</script>

<SupplierForm
	onsaved={() => {
		toast.show(text.saved, 'ok');
		void goto('/pemasok', { replaceState: true });
	}}
	onclose={() => void goto('/pemasok')}
/>
