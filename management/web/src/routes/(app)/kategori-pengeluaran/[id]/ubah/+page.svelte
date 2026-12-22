<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { expenseCategoriesApi, type ExpenseCategory } from '$mgmt/payables/api';
	import ExpenseCategoryForm from '$mgmt/payables/ExpenseCategoryForm.svelte';
	import { expenseCategoryText as text } from '$mgmt/text';

	let item = $state<ExpenseCategory | null>(null);
	let problem = $state('');

	async function load(): Promise<void> {
		problem = '';
		try {
			item = await expenseCategoriesApi.get(page.params.id ?? '');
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
{:else if item}
	<ExpenseCategoryForm
		category={item}
		onsaved={() => {
			toast.show(text.saved, 'ok');
			void goto('/kategori-pengeluaran', { replaceState: true });
		}}
		onclose={() => void goto('/kategori-pengeluaran')}
	/>
{:else}
	<Card><SkeletonList rows={4} /></Card>
{/if}
