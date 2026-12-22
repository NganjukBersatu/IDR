import type { SoldItem } from '$lib/api/types';
import type { Column } from '$lib/components/table/types';
import { EMPTY_VALUE, formatRupiah } from '$lib/format/currency';
import { termText } from '$lib/text/terms';
import { soldItemsText } from '$lib/text/sold-items';

export const soldItemColumns: Column<SoldItem>[] = [
	{ key: 'menu', label: termText.menu, align: 'left', value: (item) => item.name },
	{ key: 'jumlah', label: termText.quantity, value: (item) => String(item.qty) },
	// Baris total gabungan banyak menu, jadi tidak punya harga per item.
	{ key: 'harga', label: soldItemsText.unitPrice, value: (item) => (item.qty > 0 && item.name !== soldItemsText.totalRow ? formatRupiah(Number(item.subtotal) / item.qty) : EMPTY_VALUE) },
	{ key: 'nilai', label: soldItemsText.value, value: (item) => formatRupiah(item.subtotal) }
];
