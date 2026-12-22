<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Badge from '$lib/components/card/Badge.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import PageHeader from '$lib/components/header/PageHeader.svelte';
	import SkeletonList from '$lib/components/skeleton/SkeletonList.svelte';
	import { format } from '$lib/text/format';
	import { account } from '$mgmt/account.svelte';
	import { setupGuideApi, type GuideStep } from '$mgmt/setup-guide/api';
	import { tour } from '$mgmt/setup-guide/tour.svelte';
	import { startGuideText as text } from '$mgmt/text';
	import { live } from '$mgmt/live/live.svelte';

	let steps = $state<GuideStep[]>([]);
	let loaded = $state(false);
	let problem = $state('');

	const byKey = $derived(new Map(steps.map((step) => [step.key, step])));
	const done = $derived(steps.filter((step) => step.done).length);

	async function load(): Promise<void> {
		problem = '';
		try {
			steps = await setupGuideApi.steps();
		} catch (error) {
			problem = userMessage(error, text.loadFailed);
		} finally {
			loaded = true;
		}
	}

	$effect(() => {
		void load();
	});

	// Data kasir yang masuk otomatis memuat ulang halaman ini dengan tenang, tanpa skeleton.
	$effect(() => live.on(() => void load()));
</script>

<PageHeader title={text.title} description={text.description} />

<div class="mt-6 flex flex-col gap-6">
	{#if problem}
		<Banner tone="danger" icon="alert-triangle">{problem}{#snippet action()}<Button label={text.retry} icon="refresh" onclick={() => void load()} />{/snippet}</Banner>
	{:else if !loaded}
		<Card><SkeletonList rows={6} /></Card>
	{:else}
		<Card>
			<p class="text-base font-semibold">{format(text.progress, { done: String(done), total: String(steps.length) })}</p>
			<p class="text-sm text-brand-muted">{text.progressNote}</p>
		</Card>
		{#each text.stages as stage (stage.title)}
			<Card>
				<CardHeader title={stage.title} description={stage.description}>
					{#snippet actions()}
						{@const firstItem = stage.items[0]}
						{@const first = firstItem && account.canOpen(firstItem.href) ? firstItem.begin : null}
						{#if first !== null}<Button label={text.tourStart} icon="player-play" variant="primary" small onclick={() => tour.start(first)} />{/if}
					{/snippet}
				</CardHeader>
				<ul class="mt-2 flex flex-col divide-y divide-brand-line">
					{#each stage.items as item (item.title)}
						{@const step = item.key ? byKey.get(item.key) : undefined}
						<li class="flex flex-wrap items-center justify-between gap-3 py-3">
							<div class="min-w-0 flex-1">
								<p class="flex flex-wrap items-center gap-2 text-base font-semibold">
									{item.title}
									{#if step}<Badge tone={step.done ? 'success' : 'neutral'}>{step.done ? text.done : text.todo}</Badge>{/if}
								</p>
								<p class="text-sm text-brand-muted">{format(item.body, { count: String(step?.count ?? 0) })}</p>
							</div>
							{#if account.canOpen(item.href)}
							<div class="flex gap-2">
								{#if item.begin !== null}<Button label={text.tourShow} variant="primary" small onclick={() => tour.start(item.begin)} />{/if}
								<Button label={text.open} variant="secondary" small href={item.href} />
							</div>
							{:else}
								<p class="max-w-sm text-sm text-brand-muted">{text.needsAccess}</p>
							{/if}
						</li>
					{/each}
				</ul>
			</Card>
		{/each}
	{/if}
</div>
