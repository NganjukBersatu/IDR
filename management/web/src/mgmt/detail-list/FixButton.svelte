<script lang="ts">
	import { goto } from '$app/navigation';
	import Button from '$lib/components/button/Button.svelte';
	import { keepDraft, replacesKey, resumeFlag } from '$mgmt/form/form-draft';
	import { correctionText } from '$mgmt/text';

	/** Membuka form catat berisi isian catatan ini; saat disimpan, catatan lama dibatalkan dan digantikan. */
	let { path, id, values }: { path: string; id: string; values: Record<string, string> } = $props();

	function start(): void {
		keepDraft(path, { ...values, [replacesKey]: id });
		void goto(`${path}?${resumeFlag}`);
	}
</script>

<Button label={correctionText.fix} icon="pencil" onclick={start} />
