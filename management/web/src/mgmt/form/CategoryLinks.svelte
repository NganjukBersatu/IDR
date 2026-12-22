<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import Button from '$lib/components/button/Button.svelte';
	import { expenseCategoryText as text } from '$mgmt/text';
	import { keepDraft } from './form-draft';

	let { draft }: { draft: () => Record<string, string> } = $props();

	// Isian disimpan dulu, lalu pengguna kembali ke halaman ini dengan isian yang sama setelah urusan kategori selesai.
	function leave(target: string): void {
		const path = page.url.pathname;
		keepDraft(path, draft());
		void goto(`${target}?kembali=${path}`);
	}
</script>

<div class="flex flex-wrap items-center gap-2">
	<Button label={text.createFromForm} icon="plus" variant="tertiary" small compact onclick={() => leave('/kategori-pengeluaran/baru')} />
	<Button label={text.manageFromForm} variant="tertiary" small compact onclick={() => leave('/kategori-pengeluaran')} />
</div>
