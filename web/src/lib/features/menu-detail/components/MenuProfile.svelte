<script lang="ts">
	import PhotoFrame from '$lib/components/media/PhotoFrame.svelte';
	import { menuText } from '$lib/text/menu';
	import { controlText } from '$lib/text/controls';
	import type { MenuItem } from '$lib/api/types';
	import Card from '$lib/components/card/Card.svelte';
	import FigureList from '$lib/components/card/FigureList.svelte';
	import { EMPTY_VALUE } from '$lib/format/currency';
	import { termText } from '$lib/text/terms';
	import { menuDetailText } from '$lib/text/menu-detail';
	import { format } from '$lib/text/format';

	let { item }: { item: MenuItem } = $props();
</script>

<Card flush>
	<div class="flex flex-col gap-3 bg-brand-soft p-4">
		<span class="text-xs font-medium text-brand-deep">{menuDetailText.photo}</span>
		<PhotoFrame src={item.image_url} alt={format(controlText.photoOf, { name: item.name })} empty={menuDetailText.noPhoto} />
	</div>
	<div class="flex flex-col gap-3 border-t border-brand-line p-4">
		<FigureList
			title={menuDetailText.information}
			figures={[
				{ label: termText.category, value: item.category_name ?? EMPTY_VALUE },
				{ label: menuText.availability, value: item.is_available ? menuText.available : termText.outOfStock }
			]}
		/>
		<section class="flex flex-col gap-1 border-t border-brand-line pt-3 text-xs">
			<h3 class="font-semibold text-brand-muted">{termText.description}</h3>
			<p class="whitespace-pre-line {item.description ? 'text-brand-ink' : 'text-brand-muted'}">{item.description ?? menuDetailText.noDescription}</p>
		</section>
	</div>
</Card>
