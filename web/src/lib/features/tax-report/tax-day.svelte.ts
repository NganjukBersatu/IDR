import { api } from '$lib/api';
import { userMessage } from '$lib/api/user-message';
import { taxReportText } from '$lib/text/tax-report';
import type { DailyTotals, TransactionReport } from '$lib/api/types';
import { pageSize } from '$lib/components/pager/size.svelte';
import { ListSort, sortKeys } from '$lib/components/table/list-sort.svelte';
import { isDay } from '$lib/date/range';
import { collectPages } from '../manage/collect';
import { taxOrderColumns } from './columns';

/** Pajak satu hari bisnis: angka ringkasnya dan transaksi yang membentuknya. */
export class TaxDayState {
	readonly valid: boolean;
	totals = $state<DailyTotals | null>(null);
	orders = $state<TransactionReport | null>(null);
	error = $state('');
	page = $state(1);
	private token = 0;

	readonly sort = new ListSort('pajak-transaksi', sortKeys(taxOrderColumns), () => this.setPage(1));

	constructor(readonly day: string) {
		this.valid = isDay(day);
	}

	setPage(page: number): void {
		this.page = page;
		void this.load();
	}

	async load(): Promise<void> {
		const token = ++this.token;
		this.error = '';
		try {
			const [overview, orders] = await Promise.all([api.reports.dailyOverview({ start: this.day, end: this.day }), this.fetch(this.page, pageSize.value)]);
			if (token !== this.token) return;
			this.totals = overview.total;
			this.orders = orders;
		} catch (error) {
			if (token === this.token) this.error = userMessage(error, taxReportText.loadFailed);
		}
	}

	/** Semua transaksi hari itu, untuk unduhan. */
	exportRows() {
		return collectPages(async (page, size) => {
			const result = await this.fetch(page, size);
			return { items: result.rows, total: result.count };
		});
	}

	private fetch(page: number, size: number): Promise<TransactionReport> {
		return api.reports.transactions({ start: this.day, end: this.day, group: 'all', include_voided: false, sort: this.sort.param, page, per_page: size });
	}
}
