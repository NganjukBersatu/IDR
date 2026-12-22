<script lang="ts">
	import { onMount } from 'svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Modal from '$lib/components/dialog/Modal.svelte';
	import { WEB_RELEASE } from '../release';
	import { WhatsNewState } from '../whats-new.svelte';
	import { releaseText } from '$lib/text/release';
	import { format } from '$lib/text/format';

	const whatsNew = new WhatsNewState();

	onMount(() => void whatsNew.load());

	const sections = [
		{ title: releaseText.updated, notes: WEB_RELEASE.notes },
		{ title: releaseText.fixed, notes: WEB_RELEASE.fixes },
		{ title: releaseText.removed, notes: WEB_RELEASE.removed }
	].filter((section) => section.notes.length > 0);
</script>

<Modal open={whatsNew.open} size="sm" title={releaseText.title} description={format(releaseText.version, { version: WEB_RELEASE.version })} onclose={() => whatsNew.close()}>
	<div class="flex flex-col gap-5">
		{#each sections as section (section.title)}
			<section>
				<!-- Satu bagian saja tidak perlu judul: judul dialog sudah menyebutnya. -->
				{#if sections.length > 1}<h3 class="mb-2 text-xs font-bold text-brand-muted">{section.title}</h3>{/if}
				<ul class="flex flex-col divide-y divide-brand-line">
					{#each section.notes as note (note.text)}
						<li class="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
							<span class="flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-brand">
								<i class="ti ti-{note.icon} text-xl" aria-hidden="true"></i>
							</span>
							<span class="text-sm text-brand-ink">{note.text}</span>
						</li>
					{/each}
				</ul>
			</section>
		{/each}
	</div>
	{#snippet footer()}
		<p class="text-xs text-brand-muted tablet:mr-auto">{releaseText.shownOnce}</p>
		<Button label={releaseText.understood} variant="primary" onclick={() => whatsNew.close()} />
	{/snippet}
</Modal>
