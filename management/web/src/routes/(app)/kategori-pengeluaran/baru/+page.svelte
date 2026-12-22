<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { resumeFlag, safeReturnPath } from '$mgmt/form/form-draft';
	import ExpenseCategoryForm from '$mgmt/payables/ExpenseCategoryForm.svelte';
	import { expenseCategoryText as text } from '$mgmt/text';

	const back = $derived(safeReturnPath(page.url.searchParams.get('kembali')));
	const backTo = $derived(back ? `${back}?${resumeFlag}=1` : '/kategori-pengeluaran');
</script>

<ExpenseCategoryForm
	onsaved={() => {
		toast.show(text.saved, 'ok');
		void goto(backTo, { replaceState: true });
	}}
	onclose={() => void goto(backTo)}
/>
