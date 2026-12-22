import { userMessage } from '$lib/api/user-message';
import type { SoldItem, SoldItemPage } from '$lib/api/types';
import { collectPages } from '../manage/collect';
import { pageSize } from '$lib/components/pager/size.svelte';
import { soldItemsText } from '$lib/text/sold-items';

/** The menus sold under one scope, a session or a range of days; the scope is whatever `read` asks the server for. */
export class SoldItemsState {
	data = $state<SoldItemPage | null>(null);
	loading = $state(true);
	error = $state('');
	page = $state(1);
	private token = 0;

	constructor(private readonly read: (page: number, size: number) => Promise<SoldItemPage>) {}

	/** Back to the first page, for a scope that has just changed. */
	restart(): Promise<void> {
		this.page = 1;
		return this.load();
	}

	setPage(page: number): void {
		this.page = page;
		void this.load();
	}

	/** Every menu of the scope for a download, with a closing row of the totals over all of them. */
	async exportRows(): Promise<SoldItem[]> {
		let totals: SoldItem | null = null;
		const items = await collectPages(async (page, size) => {
			const result = await this.read(page, size);
			totals = { name: soldItemsText.totalRow, qty: result.quantity_total, subtotal: result.subtotal_total };
			return { items: result.items, total: result.total };
		});
		return totals === null ? items : [...items, totals];
	}

	/** Reloads without dimming or clearing: what the screen shows stays until the fresh data arrives. */
	refresh(): Promise<void> {
		return this.load(true);
	}

	async load(quiet = false): Promise<void> {
		const token = ++this.token;
		if (!quiet) {
			this.loading = true;
			this.error = '';
		}
		try {
			const data = await this.read(this.page, pageSize.value);
			if (token === this.token) this.data = data;
		} catch (error) {
			if (token !== this.token || quiet) return;
			this.data = null;
			this.error = userMessage(error, soldItemsText.loadFailed);
		} finally {
			if (token === this.token) this.loading = false;
		}
	}
}
