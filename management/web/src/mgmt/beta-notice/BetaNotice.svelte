<script lang="ts">
	import Button from '$lib/components/button/Button.svelte';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import { recall, remember } from '$lib/stores/memory';
	import { betaNoticeText as text } from '$mgmt/text';

	const KEY = 'pemberitahuan.beta';
	const SEEN = 'dilihat';

	// shortcut: diingat per akun dan usaha di peramban ini, pindah ke server bila harus sekali untuk semua perangkat.
	let open = $state(recall(KEY) !== SEEN);

	function acknowledge(): void {
		remember(KEY, SEEN);
		open = false;
	}
</script>

<Modal {open} title={text.title} size="sm" onclose={acknowledge}>
	<div class="flex flex-col gap-3 text-sm leading-6 text-brand-ink">
		<p>{text.meaning}</p>
		<ul class="list-disc space-y-1 pl-5">
			{#each text.points as point (point)}
				<li>{point}</li>
			{/each}
		</ul>
	</div>
	{#snippet footer()}
		<Button label={text.acknowledge} variant="primary" onclick={acknowledge} />
	{/snippet}
</Modal>
