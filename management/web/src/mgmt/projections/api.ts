import type { ExportFormat } from '$lib/export/table';
import { download, request } from '../api';
import { query } from '../ledger/api';

export type ProjectionWeek = { start: string; end: string; opening_cash: string; estimated_net_inflow: string; known_obligations: string; closing_cash: string };
export type CashProjection = {
	on: string;
	cash: string;
	daily_estimate: string | null;
	days_needed: number;
	weeks: ProjectionWeek[];
	undated_obligations: { payables: string; loans: string; sales_tax: string; total: string };
	first_shortfall_week: string | null;
	first_shortfall_amount: string | null;
};
export type Assumptions = { sales_change_percent: string; cost_of_sales_change_percent: string; payroll_change_percent: string; fixed_cost_change: string };
export type MonthFigures = { sales: string; variable_costs: string; payroll: string; other_fixed_costs: string; other_net: string; net_profit: string };
export type ProjectedMonth = MonthFigures & { month: string; loss: boolean };
export type WeekdayFigures = { weekday: number; average_sales: string; average_profit: string; loss: boolean };
export type OutletFigures = { outlet_id: string; average_sales: string; average_net_profit: string; loss: boolean };
export type ProfitProjection = {
	on: string;
	assumptions: Assumptions;
	base_start: string | null;
	base_end: string | null;
	base_months: number;
	days_needed: number;
	base: MonthFigures | null;
	months: ProjectedMonth[];
	break_even_monthly_sales: string | null;
	break_even_daily_sales: string | null;
	weekdays: WeekdayFigures[];
	outlets: OutletFigures[];
};

const BASE = '/financial-statements';

export const projectionApi = {
	cash: (weeks: number, outletId: string | null): Promise<CashProjection> => request('GET', `${BASE}/cash-projection?${query({ weeks: String(weeks), outlet_id: outletId })}`),
	exportCash: (weeks: number, outletId: string | null, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/cash-projection/export?${query({ weeks: String(weeks), outlet_id: outletId })}`, fileFormat),
	exportProfit: (months: number, outletId: string | null, assumptions: Assumptions, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> =>
		download(`${BASE}/profit-projection/export?${query({ months: String(months), outlet_id: outletId, ...assumptions })}`, fileFormat),
	profit: (months: number, outletId: string | null, assumptions: Assumptions): Promise<ProfitProjection> =>
		request('GET', `${BASE}/profit-projection?${query({ months: String(months), outlet_id: outletId, ...assumptions })}`)
};
