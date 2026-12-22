import type { ExportFormat } from '$lib/export/table';
import { download, request } from '../api';

export type AccountKind = 'asset' | 'liability' | 'equity' | 'income' | 'cogs' | 'expense';
export type AccountOrigin = 'owner' | 'system' | 'linked';
export type Account = { id: string; code: string; name: string; kind: AccountKind; system: boolean; system_key: string | null; editable: boolean; archived: boolean; origin: AccountOrigin };
export type AccountDetail = Account & { has_entries: boolean };
export type AccountChange = { name?: string; code?: string; kind?: AccountKind; archived?: boolean };
export type BalanceRow = { account_id: string; code: string; name: string; kind: AccountKind; opening: string; debit: string; credit: string; closing: string };
export type TrialBalance = { start: string; end: string; rows: BalanceRow[]; total_debit: string; total_credit: string };
export type Movement = { entry_id: string; entry_date: string; memo: string; source_type: string; reversal: boolean; debit: string; credit: string; running_balance: string };
export type LedgerPage = { account: Account; opening: string; rows: Movement[]; next_page_token: string | null };
export type EntryLine = { account_id: string; account_code: string; account_name: string; outlet_id: string | null; debit: string; credit: string };
export type Entry = {
	id: string;
	entry_date: string;
	original_date: string | null;
	source_type: string;
	revision: number;
	memo: string;
	outlet_id: string | null;
	reverses_entry_id: string | null;
	reversed: boolean;
	lines: EntryLine[];
};
export type EntryPage = { rows: Entry[]; next_page_token: string | null };
export type Period = { month_start: string; closed: boolean };
export type ManualLine = { account_id: string; debit: string; credit: string };
export type ManualEntry = { entry_date: string; memo: string; outlet_id: string | null; lines: ManualLine[]; replaces_id?: string };
export type Range = { start: string; end: string; outlet_id: string | null };
export type StockRow = {
	ingredient_id: string;
	name: string;
	opening_qty: string;
	opening_value: string;
	in_qty: string;
	in_value: string;
	sale_value: string;
	usage_value: string;
	waste_value: string;
	rnd_value: string;
	adjustment_value: string;
	closing_qty: string;
	closing_value: string;
};
export type PaymentMethod = { id: string; outlet_name: string; label: string; fee_percent: string; active: boolean; account_id: string; chosen: boolean };
export type CashAccount = { id: string; name: string };
export type PaymentMethods = { methods: PaymentMethod[]; cash_accounts: CashAccount[] };
export type StockMutations = { start: string; end: string; rows: StockRow[]; total_opening: string; total_closing: string };

export function query(values: Record<string, string | null | undefined>): string {
	const params = new URLSearchParams();
	for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
	return params.toString();
}

const BASE = '/ledger';

export const ledgerApi = {
	accounts: (): Promise<Account[]> => request('GET', `${BASE}/accounts`),
	account: (id: string): Promise<AccountDetail> => request('GET', `${BASE}/accounts/${id}`),
	suggestedCode: (kind: AccountKind): Promise<{ code: string }> => request('GET', `${BASE}/accounts/next-code?kind=${kind}`),
	createAccount: (name: string, kind: AccountKind, code: string | null): Promise<AccountDetail> => request('POST', `${BASE}/accounts`, { name, kind, code }),
	changeAccount: (id: string, change: AccountChange): Promise<AccountDetail> => request('PATCH', `${BASE}/accounts/${id}`, change),
	deleteAccount: (id: string): Promise<void> => request('DELETE', `${BASE}/accounts/${id}`),
	trialBalance: (range: Range): Promise<TrialBalance> => request('GET', `${BASE}/trial-balance?${query(range)}`),
	exportTrialBalance: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/trial-balance/export?${query(range)}`, fileFormat),
	exportMovements: (accountId: string, range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/accounts/${accountId}/movements/export?${query(range)}`, fileFormat),
	exportJournals: (range: Range, search: string, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`${BASE}/journals/export?${query({ ...range, q: search })}`, fileFormat),
	exportStockMutations: (range: Range, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> => download(`/stock/mutations/export?${query(range)}`, fileFormat),
	journals: (range: Range, search: string, pageToken: string | null): Promise<EntryPage> => request('GET', `${BASE}/journals?${query({ ...range, q: search, page_token: pageToken })}`),
	journal: (entryId: string): Promise<Entry> => request('GET', `${BASE}/journals/${entryId}`),
	movements: (accountId: string, range: Range, pageToken: string | null): Promise<LedgerPage> =>
		request('GET', `${BASE}/accounts/${accountId}/movements?${query({ ...range, page_token: pageToken })}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; mengirim ulang dengan kunci yang sama tidak mencatat jurnal dua kali. */
	record: (entry: ManualEntry, idempotencyKey: string): Promise<Entry> => request('POST', `${BASE}/journals`, entry, { 'Idempotency-Key': idempotencyKey }),
	reverse: (entryId: string, memo: string): Promise<Entry> => request('POST', `${BASE}/journals/${entryId}:reverse`, { memo }),
	periods: (): Promise<Period[]> => request('GET', `${BASE}/periods`),
	paymentMethods: (): Promise<PaymentMethods> => request('GET', `${BASE}/payment-methods`),
	chooseDestination: (methodId: string, accountId: string | null): Promise<void> => request<void>('PUT', `${BASE}/payment-methods/${methodId}`, { account_id: accountId }),
	cashAccounts: (): Promise<CashAccount[]> => request('GET', `${BASE}/cash-accounts`),
	addCashAccount: (name: string): Promise<CashAccount> => request('POST', `${BASE}/cash-accounts`, { name }),
	stockMutations: (range: Range): Promise<StockMutations> => request('GET', `/stock/mutations?${query(range)}`),
	setPeriod: (monthStart: string, closed: boolean): Promise<Period> => request('PUT', `${BASE}/periods`, { month_start: monthStart, closed })
};
