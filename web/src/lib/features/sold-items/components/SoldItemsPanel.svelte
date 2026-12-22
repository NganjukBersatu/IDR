<script lang="ts">
	import MoreButton from '$lib/components/button/MoreButton.svelte';
	import Notice from '$lib/components/card/Notice.svelte';
	import Pager from '$lib/components/pager/Pager.svelte';
	import DataTable from '$lib/components/table/DataTable.svelte';
	import { formatRupiah } from '$lib/format/currency';
	import { soldItemColumns } from '../columns';
	import type { SoldItemsState } from '../sold-items.svelte';
	import { soldItemsText } from '$lib/text/sold-items';
	import { format } from '$lib/text/format';

	/** `title` names the download of this list. */
	let { sold, empty, list, title }: { sold: SoldItemsState; empty: string; list: string; title: string } = $props();
</script>

{#if sold.error}
	<Notice text={sold.error} />
{:else if sold.data === null}
	<Notice loading text={soldItemsText.loading} />
{:else if sold.data.total === 0}
	<Notice text={empty} />
{:else}
	<div class="flex justify-end px-4 pt-3 tablet:px-5">
		<MoreButton exporter={{ title, columns: soldItemColumns, rows: () => sold.exportRows() }} />
	</div>
	<DataTable columns={soldItemColumns} rows={sold.data.items} rowKey={(item) => item.name} trailing="nilai" loading={sold.loading} />
	<div class="border-t border-brand-line px-4 pb-4 tablet:px-5">
		<p class="pt-3 text-sm font-semibold text-brand-ink">{format(soldItemsText.totals, { quantity: sold.data.quantity_total, value: formatRupiah(sold.data.subtotal_total) })}</p>
		<Pager page={sold.data.page} total={sold.data.total} unit={soldItemsText.unit} {list} disabled={sold.loading} onchange={(page) => sold.setPage(page)} />
	</div>
{/if}
