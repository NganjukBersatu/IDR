import { request } from '../api';
import { query } from '../ledger/api';

export type OperatingExpense = { id: string; outlet_id: string; cash_account_id: string; category_id: string | null; spent_on: string; amount: string; description: string; voided: boolean };
export type OperatingExpenseDraft = { replaces_id?: string; outlet_id: string; cash_account_id: string; category_id: string | null; spent_on: string; amount: string; description: string };
export type Choice = { id: string; name: string };
export type ExpenseChoices = { cash_accounts: Choice[]; categories: Choice[] };

const EXPENSES = '/operating-expenses';

export const operatingExpensesApi = {
	list: (outletId: string | null, pageToken: string | null, includeVoided = false): Promise<{ expenses: OperatingExpense[]; next_page_token: string }> =>
		request('GET', `${EXPENSES}?${query({ outlet_id: outletId, page_token: pageToken, include_voided: includeVoided ? 'true' : null })}`),
	get: (id: string): Promise<OperatingExpense> => request('GET', `${EXPENSES}/${id}`),
	choices: (): Promise<ExpenseChoices> => request('GET', `${EXPENSES}/choices`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; kiriman ulang tidak mencatat dua kali. */
	create: (draft: OperatingExpenseDraft, idempotencyKey: string): Promise<OperatingExpense> => request('POST', EXPENSES, draft, { 'Idempotency-Key': idempotencyKey }),
	void: (id: string): Promise<OperatingExpense> => request('POST', `${EXPENSES}/${id}:void`)
};
