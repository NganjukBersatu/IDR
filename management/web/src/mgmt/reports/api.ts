import type { ExportFormat } from '$lib/export/table';
import { download, request } from '../api';
import { query, type Range } from '../ledger/api';

export type AccountAmount = { account_id: string; code: string; name: string; amount: string };
export type Section = { rows: AccountAmount[]; total: string };
export type ProfitAndLoss = {
	start: string;
	end: string;
	revenue: Section;
	cost_of_sales: Section;
	gross_profit: string;
	operating_expenses: Section;
	operating_profit: string;
	other_income: Section;
	other_expenses: Section;
	net_profit: string;
};
export type FinancialPosition = {
	on: string;
	assets: Section;
	liabilities: Section;
	equity: Section;
	accumulated_profit: string;
	total_equity: string;
	total_liabilities_and_equity: string;
	goods_received_unbilled: string;
	balanced: boolean;
};
export type BusinessSummary = {
	on: string;
	paid_in_capital: string;
	loans: string;
	total_investment: string;
	capital_expenditure: string;
	pre_operating_costs: string;
	cash: string;
	net_profit_this_month: string;
	average_months: number;
	average_operating_cash_flow: string | null;
	unrecovered_investment: string;
	payback_months: string | null;
	tax_reserve: string;
	goods_received_unbilled: string;
};
export type EquityRow = { account_id: string; code: string; name: string; opening: string; change: string; closing: string };
export type EquityChanges = {
	start: string;
	end: string;
	rows: EquityRow[];
	profit_opening: string;
	net_profit: string;
	profit_closing: string;
	total_opening: string;
	total_change: string;
	total_closing: string;
};
export type ExpenseRow = { account_id: string; code: string; name: string; amount: string; previous_amount: string; share_percent: string | null; sales_percent: string | null };
export type ExpenseDetail = { memo: string; amount: string; entries: number };
export type OperatingExpenses = { start: string; end: string; previous_start: string; rows: ExpenseRow[]; total: string; previous_total: string; sales: string; sales_percent: string | null; other_details: ExpenseDetail[] };
export type SupplierDebt = { supplier_id: string | null; name: string | null; open_count: number; remaining: string; overdue: string; nearest_due: string | null };
export type LoanDebt = { loan_id: string; lender: string; remaining: string; due_on: string | null; overdue: boolean };
export type AccountBalance = { account_id: string; system_key: string; name: string; amount: string };
export type Obligations = {
	on: string;
	suppliers: SupplierDebt[];
	loans: LoanDebt[];
	liabilities: AccountBalance[];
	receivables: AccountBalance[];
	total_debt: string;
	total_receivable: string;
	total_overdue: string;
};
export type CategoryRow = {
	category_id: string;
	name: string | null;
	qty: number;
	sales: string;
	cost: string;
	gross_profit: string;
	margin_percent: string | null;
	share_percent: string | null;
};
export type Ratios = { gross_margin_percent: string | null; net_margin_percent: string | null; cost_of_sales_percent: string | null; expense_percent: string | null };
export type DailyCategorySale = { day: string; category_id: string; name: string | null; qty: number; sales: string };
export type CategorySales = { start: string; end: string; rows: DailyCategorySale[] };
export type CategoryProfit = { start: string; end: string; rows: CategoryRow[]; total_sales: string; total_cost: string; ratios: Ratios };
export type SetupStep = { key: 'opening_balances' | 'capital' | 'pay_terms'; count: number };
export type FlowSection = 'operating' | 'investing' | 'financing' | 'opening';
export type FlowRow = { account_id: string; code: string; name: string; inflow: string; outflow: string; net: string };
export type FlowGroup = { section: FlowSection; rows: FlowRow[]; net: string };
export type CashFlow = { start: string; end: string; opening_cash: string; groups: FlowGroup[]; net_change: string; closing_cash: string };

const BASE = '/financial-statements';

export type Holding = { name: string | null; amount: string };
export type MonthFigures = { month: string; revenue: string; cost_of_sales: string; operating_expenses: string; other_expenses: string; net_profit: string };
export type CashMonth = { month: string; inflow: string; outflow: string };
export type Dashboard = {
	synced_at: string | null;
	months: MonthFigures[];
	cash_months: CashMonth[];
	last_month_to_date: MonthFigures;
	statement: ProfitAndLoss;
	leaks: { name: string; last_month: string; this_month: string }[];
	fixed_assets: { cost: string; depreciated: string; book_value: string; depreciation_this_month: string };
	month_end: { gross_profit: string; expenses: string; net_profit: string } | null;
	days: { day: string; gross_profit: string; net_profit: string }[];
	costs: { name: string; last_month: string; this_month: string }[];
	composition: Holding[];
	cash_accounts: Holding[];
	assets: Holding[];
	total_assets: string;
	liabilities: Holding[];
	total_liabilities: string;
};

export const reportApi = {
	dashboard: (outletId: string | null): Promise<Dashboard> => request('GET', `${BASE}/dashboard?${query({ outlet_id: outletId })}`),
	profitAndLoss: (range: Range): Promise<ProfitAndLoss> => request('GET', `${BASE}/profit-and-loss?${query(range)}`),
	financialPosition: (on: string, outletId: string | null): Promise<FinancialPosition> => request('GET', `${BASE}/financial-position?${query({ on, outlet_id: outletId })}`),
	exportProfitAndLoss: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/profit-and-loss/export?${query(range)}`, fileFormat),
	equityChanges: (range: Range): Promise<EquityChanges> => request('GET', `${BASE}/equity-changes?${query(range)}`),
	operatingExpenses: (range: Range): Promise<OperatingExpenses> => request('GET', `${BASE}/operating-expenses?${query(range)}`),
	obligations: (outletId: string | null): Promise<Obligations> => request('GET', `${BASE}/obligations?${query({ outlet_id: outletId })}`),
	categoryProfit: (range: Range): Promise<CategoryProfit> => request('GET', `${BASE}/category-profit?${query(range)}`),
	categorySales: (range: Range): Promise<CategorySales> => request('GET', `${BASE}/category-sales?${query(range)}`),
	exportCategorySales: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/category-sales/export?${query(range)}`, fileFormat),
	exportCashFlow: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/cash-flow/export?${query(range)}`, fileFormat),
	exportEquityChanges: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/equity-changes/export?${query(range)}`, fileFormat),
	exportOperatingExpenses: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/operating-expenses/export?${query(range)}`, fileFormat),
	exportCategoryProfit: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/category-profit/export?${query(range)}`, fileFormat),
	exportFinancialPosition: (on: string, outletId: string | null, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/financial-position/export?${query({ on, outlet_id: outletId })}`, fileFormat),
	exportObligations: (outletId: string | null, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/obligations/export?${query({ outlet_id: outletId })}`, fileFormat),
	cashFlow: (range: Range): Promise<CashFlow> => request('GET', `${BASE}/cash-flow?${query(range)}`),
	summary: (outletId: string | null): Promise<BusinessSummary> => request('GET', `${BASE}/summary?${query({ outlet_id: outletId })}`),
	setupSteps: (outletId: string | null): Promise<SetupStep[]> => request('GET', `${BASE}/setup-steps?${query({ outlet_id: outletId })}`)
};
