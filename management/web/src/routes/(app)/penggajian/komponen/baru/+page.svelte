<script lang="ts">
	import { goto } from '$app/navigation';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import PayrollComponentForm from '$mgmt/payroll/PayrollComponentForm.svelte';
	import { componentText as text } from '$mgmt/text';
</script>

<PayrollComponentForm
	onsaved={() => {
		toast.show(text.saved, 'ok');
		void goto('/penggajian/komponen', { replaceState: true });
	}}
	onclose={() => void goto('/penggajian/komponen')}
/>
