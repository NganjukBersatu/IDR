import { api } from '$lib/api';
import type { DailyOverview } from '$lib/api/types';
import { createReportFilters } from '../report/filters';
import { rangeParams, ReportState, type ReportQuery } from '../report/report.svelte';

export class TaxReportState extends ReportState<ReportQuery, DailyOverview> {
	filters = createReportFilters([]);
	protected override readonly paging = 'client';

	get query(): ReportQuery {
		return { branch: this.filters.get('cabang'), range: this.filters.range('rentang') };
	}

	/** Hanya hari yang ada penjualannya, urutan tanggal dari server. */
	get days() {
		return this.data?.rows.filter((row) => Number(row.income_total) !== 0) ?? [];
	}

	// Angka pajak sama persis dengan Overview Keuangan karena sumbernya satu.
	protected fetch(query: ReportQuery): Promise<DailyOverview> {
		return api.reports.dailyOverview(rangeParams(query.range));
	}
}
