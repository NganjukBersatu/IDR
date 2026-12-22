<script lang="ts">
	import { access } from '$lib/auth/access.svelte';
	import PageButton from '$lib/components/button/PageButton.svelte';
	import TextButton from '$lib/components/button/TextButton.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CardHeader from '$lib/components/card/CardHeader.svelte';
	import { tones, type Tone } from '$lib/components/card/tone';
	import Pager from '$lib/components/pager/Pager.svelte';
	import { pageSize } from '$lib/components/pager/size.svelte';
	import type { Snippet } from 'svelte';
	import { PREVIEW_ROWS, type IssueGroup } from '../issues.svelte';
	import { issueText } from '$lib/text/issues';
	import { format } from '$lib/text/format';

	type Row = IssueGroup['rows'][number];
	// action: tombol perbaikan langsung di samping baris, untuk jenis temuan yang bisa dibereskan tanpa pindah halaman.
	let { group, tone, onpage, onexpand, action }: { group: IssueGroup; tone: Tone; onpage: (page: number) => void; onexpand: () => void; action?: Snippet<[Row]> } = $props();

	const ROW = 'flex items-center justify-between gap-3 px-4 py-3 text-sm tablet:px-5';
</script>

<Card flush class="flex h-full flex-col">
	<CardHeader divided title={group.title} description={format(issueText.rowsInPeriod, { count: group.total })} {tone}>
		{#snippet actions()}
			<PageButton page={group.link} />
		{/snippet}
	</CardHeader>

	<ul class="flex-1 divide-y divide-brand-line">
		{#each group.rows as row, index (index)}
			<li class="flex items-center">
				{#if access.opens(row.link.page.screen)}
					<a href={row.link.path} class="{ROW} min-w-0 flex-1 hover:bg-brand-page focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand">
						{@render content(row)}
						<i class="ti ti-chevron-right shrink-0 text-brand-faint" aria-hidden="true"></i>
					</a>
				{:else}
					<div class="{ROW} min-w-0 flex-1">{@render content(row)}</div>
				{/if}
				{#if action}
					<div class="shrink-0 pr-4 tablet:pr-5">{@render action(row)}</div>
				{/if}
			</li>
		{/each}
	</ul>

	{#if group.total > PREVIEW_ROWS}
		<div class="flex flex-col gap-2 border-t border-brand-line px-4 py-3 text-xs text-brand-muted tablet:px-5">
			{#if group.expanded && group.total > pageSize.value}
				<Pager page={group.page} total={group.total} unit="baris" list={group.kind} onchange={onpage} />
			{/if}
			<TextButton label={group.expanded ? issueText.showLess : format(issueText.viewAllRows, { count: group.total })} onclick={onexpand} />
		</div>
	{/if}
</Card>

{#snippet content(row: Row)}
	<span class="flex min-w-0 flex-1 flex-col">
		<span class="font-medium text-brand-ink">{row.main}</span>
		{#if row.meta}
			<span class="text-xs text-brand-muted">{row.meta}</span>
		{/if}
	</span>
	{#if row.figure}
		<span class="shrink-0 text-right font-semibold {tones[tone].ink}">{row.figure}</span>
	{/if}
{/snippet}