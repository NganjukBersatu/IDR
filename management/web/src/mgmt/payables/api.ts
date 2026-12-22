import { request } from '../api';
import { query } from '../ledger/api';

export type PayableKind = 'bill' | 'purchase';
export type ItemKind = 'stock' | 'non_stock';
export type PayableStatus = 'unpaid' | 'partial' | 'paid' | 'void';
export type StatusFilter = 'open' | 'paid' | 'void' | 'all';
export type Payable = {
	id: string;
	kind: PayableKind;
	item_kind: ItemKind;
	outlet_id: string;
	supplier_id: string | null;
	category_id: string | null;
	document_date: string;
	due_date: string | null;
	amount: string;
	paid_amount: string;
	remaining_amount: string;
	status: PayableStatus;
	description: string;
	reference: string | null;
	etag: string;
};
export type PayablePage = { payables: Payable[]; next_page_token: string };
export type PayableDraft = {
	kind: PayableKind;
	item_kind: ItemKind;
	outlet_id: string;
	supplier_id: string | null;
	category_id: string | null;
	document_date: string;
	due_date: string | null;
	amount: string;
	description: string;
	reference: string | null;
};
export type PayableChange = Partial<Omit<PayableDraft, 'kind' | 'item_kind' | 'outlet_id'>>;
export type PayablePayment = {
	id: string;
	payable_id: string;
	paid_on: string;
	amount: string;
	source: 'manual' | 'pos_expense';
	fund_account_id: string | null;
	pos_expense_id: string | null;
	note: string | null;
	voided: boolean;
};
export type PaymentDraft = { paid_on: string; amount: string; fund_account_id: string; note: string | null };
export type FundAccount = { id: string; name: string };
export type PayableFilter = { status: StatusFilter; outlet_id: string | null; supplier_id: string | null; kind: PayableKind | null; q?: string };

export type Supplier = { id: string; outlet_id: string | null; name: string; phone: string | null; note: string | null; archived: boolean; etag: string };
export type SupplierPage = { suppliers: Supplier[]; next_page_token: string };
export type SupplierDraft = { name: string; outlet_id: string | null; phone: string | null; note: string | null };
export type ExpenseCategory = { id: string; name: string; archived: boolean; etag: string };
export type ExpenseCategoryPage = { categories: ExpenseCategory[]; next_page_token: string };

const PAYABLES = '/payables';
const SUPPLIERS = '/suppliers';
const ifMatch = (etag: string): Record<string, string> => ({ 'If-Match': etag });

export const payablesApi = {
	list: (filter: PayableFilter, pageToken: string | null): Promise<PayablePage> =>
		request('GET', `${PAYABLES}?${query({ status: filter.status, outlet_id: filter.outlet_id, supplier_id: filter.supplier_id, kind: filter.kind, q: filter.q, page_token: pageToken })}`),
	get: (id: string): Promise<Payable> => request('GET', `${PAYABLES}/${id}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; mengirim ulang dengan kunci yang sama tidak mencatat tagihan dua kali. */
	create: (draft: PayableDraft, idempotencyKey: string): Promise<Payable> => request('POST', PAYABLES, draft, { 'Idempotency-Key': idempotencyKey }),
	update: (id: string, etag: string, change: PayableChange): Promise<Payable> => request('PATCH', `${PAYABLES}/${id}`, change, ifMatch(etag)),
	void: (id: string, etag: string): Promise<Payable> => request('POST', `${PAYABLES}/${id}:void`, undefined, ifMatch(etag)),
	payments: (id: string): Promise<{ payments: PayablePayment[] }> => request('GET', `${PAYABLES}/${id}/payments`),
	pay: (id: string, draft: PaymentDraft, idempotencyKey: string): Promise<PayablePayment> => request('POST', `${PAYABLES}/${id}/payments`, draft, { 'Idempotency-Key': idempotencyKey }),
	voidPayment: (id: string, paymentId: string): Promise<PayablePayment> => request('POST', `${PAYABLES}/${id}/payments/${paymentId}:void`),
	fundAccounts: (): Promise<FundAccount[]> => request('GET', `${PAYABLES}/fund-accounts`)
};

export const suppliersApi = {
	list: (archived: boolean, pageToken: string | null, pageSize?: number, search?: string): Promise<SupplierPage> =>
		request('GET', `${SUPPLIERS}?${query({ archived: archived ? 'true' : null, q: search, page_token: pageToken, page_size: pageSize ? String(pageSize) : null })}`),
	get: (id: string): Promise<Supplier> => request('GET', `${SUPPLIERS}/${id}`),
	create: (draft: SupplierDraft): Promise<Supplier> => request('POST', SUPPLIERS, draft),
	update: (id: string, etag: string, change: Partial<SupplierDraft>): Promise<Supplier> => request('PATCH', `${SUPPLIERS}/${id}`, change, ifMatch(etag)),
	remove: (id: string, etag: string): Promise<void> => request<void>('DELETE', `${SUPPLIERS}/${id}`, undefined, ifMatch(etag)),
	archive: (id: string, etag: string): Promise<Supplier> => request('POST', `${SUPPLIERS}/${id}:archive`, undefined, ifMatch(etag)),
	restore: (id: string, etag: string): Promise<Supplier> => request('POST', `${SUPPLIERS}/${id}:restore`, undefined, ifMatch(etag))
};

const CATEGORIES = '/expense-categories';

export const expenseCategoriesApi = {
	list: (pageToken: string | null, pageSize?: number, archived = false): Promise<ExpenseCategoryPage> =>
		request('GET', `${CATEGORIES}?${query({ archived: archived ? 'true' : null, page_token: pageToken, page_size: pageSize ? String(pageSize) : null })}`),
	get: (id: string): Promise<ExpenseCategory> => request('GET', `${CATEGORIES}/${id}`),
	create: (draft: { name: string }): Promise<ExpenseCategory> => request('POST', CATEGORIES, draft),
	rename: (id: string, etag: string, draft: { name: string }): Promise<ExpenseCategory> => request('PATCH', `${CATEGORIES}/${id}`, draft, ifMatch(etag)),
	remove: (id: string, etag: string): Promise<void> => request<void>('DELETE', `${CATEGORIES}/${id}`, undefined, ifMatch(etag)),
	archive: (id: string, etag: string): Promise<ExpenseCategory> => request('POST', `${CATEGORIES}/${id}:archive`, undefined, ifMatch(etag)),
	restore: (id: string, etag: string): Promise<ExpenseCategory> => request('POST', `${CATEGORIES}/${id}:restore`, undefined, ifMatch(etag))
};
