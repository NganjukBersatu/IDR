import { flowSectionText, reportText as text } from '../text';
import type { CashFlow, EquityChanges, FinancialPosition, ProfitAndLoss, Section } from './api';
import type { StatementLine } from './Statement.svelte';

function section(key: string, heading: string, part: Section, extra: StatementLine[], total: { label: string; amount: string } | null, keepEmpty = false): StatementLine[] {
	if (part.rows.length === 0 && extra.length === 0 && !keepEmpty) return [];
	const rows: StatementLine[] = part.rows.map((row) => ({ key: `${key}:${row.account_id}`, label: row.name, level: 'row', amount: row.amount, accountId: row.account_id }));
	const closing: StatementLine[] = total ? [{ key: `${key}:total`, label: total.label, level: 'subtotal', amount: total.amount }] : [];
	return [{ key, label: heading, level: 'heading' }, ...rows, ...extra, ...closing];
}

export function profitAndLossLines(data: ProfitAndLoss): StatementLine[] {
	return [
		...section('revenue', text.revenue, data.revenue, [], { label: text.totalRevenue, amount: data.revenue.total }),
		...section('cost', text.costOfSales, data.cost_of_sales, [], { label: text.totalCostOfSales, amount: data.cost_of_sales.total }),
		{ key: 'gross', label: text.grossProfit, level: 'subtotal', amount: data.gross_profit },
		...section('operating', text.operatingExpenses, data.operating_expenses, [], { label: text.totalOperatingExpenses, amount: data.operating_expenses.total }),
		{ key: 'operating-profit', label: text.operatingProfit, level: 'subtotal', amount: data.operating_profit },
		...section('other-income', text.otherIncome, data.other_income, [], null),
		...section('other-expenses', text.otherExpenses, data.other_expenses, [], null),
		{ key: 'net', label: text.netProfit, level: 'result', amount: data.net_profit }
	];
}

export function positionLines(data: FinancialPosition): StatementLine[] {
	const profit: StatementLine = { key: 'equity:profit', label: text.accumulatedProfit, level: 'row', amount: data.accumulated_profit };
	return [
		...section('assets', text.assets, data.assets, [], { label: text.totalAssets, amount: data.assets.total }, true),
		...section('liabilities', text.liabilities, data.liabilities, [], { label: text.totalLiabilities, amount: data.liabilities.total }, true),
		...section('equity', text.equity, data.equity, [profit], { label: text.totalEquity, amount: data.total_equity }, true),
		{ key: 'total', label: text.totalLiabilitiesAndEquity, level: 'result', amount: data.total_liabilities_and_equity }
	];
}

export function equityLines(data: EquityChanges): StatementLine[] {
	const changes: StatementLine[] = data.rows
		.filter((row) => Number(row.change) !== 0)
		.map((row) => ({ key: `change:${row.account_id}`, label: row.name, level: 'row', amount: row.change, accountId: row.account_id }));
	return [
		{ key: 'opening', label: text.openingEquity, level: 'subtotal', amount: data.total_opening },
		{ key: 'movements', label: text.equityMovements, level: 'heading' },
		...changes,
		{ key: 'profit', label: text.periodProfit, level: 'row', amount: data.net_profit },
		{ key: 'change', label: text.totalEquityChange, level: 'subtotal', amount: data.total_change },
		{ key: 'closing', label: text.closingEquity, level: 'result', amount: data.total_closing }
	];
}

/** Ringkasan arus kas per kelompok: rincian per akun lawan ada di halaman Arus Kas. */
export function cashFlowLines(data: CashFlow): StatementLine[] {
	const groups = data.groups
		.filter((group) => group.rows.length > 0)
		.flatMap((group): StatementLine[] => [
			{ key: `flow:${group.section}`, label: flowSectionText[group.section] ?? group.section, level: 'row', amount: group.net }
		]);
	return [
		{ key: 'opening', label: text.openingCash, level: 'subtotal', amount: data.opening_cash },
		...groups,
		{ key: 'change', label: text.netChange, level: 'subtotal', amount: data.net_change },
		{ key: 'closing', label: text.closingCash, level: 'result', amount: data.closing_cash }
	];
}
