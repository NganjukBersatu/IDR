import { request } from '../api';
import { query } from '../ledger/api';

export type Loan = {
	id: string;
	outlet_id: string;
	lender: string;
	principal: string;
	paid_principal: string;
	remaining: string;
	received_on: string;
	due_on: string | null;
	in_opening_balance: boolean;
	cash_account_id: string | null;
	description: string;
	voided: boolean;
	etag: string;
};
export type LoanPage = { loans: Loan[]; next_page_token: string };
export type LoanDraft = { replaces_id?: string; outlet_id: string; lender: string; principal: string; received_on: string; due_on: string | null; cash_account_id: string | null; description: string };
export type LoanPayment = { id: string; loan_id: string; cash_account_id: string; paid_on: string; principal: string; interest: string; voided: boolean };
export type LoanPaymentDraft = { cash_account_id: string; paid_on: string; principal: string; interest: string };

const LOANS = '/loans';
const idempotent = (key: string): Record<string, string> => ({ 'Idempotency-Key': key });

export const loansApi = {
	list: (outletId: string | null, pageToken: string | null, includeVoided = false): Promise<LoanPage> =>
		request('GET', `${LOANS}?${query({ outlet_id: outletId, page_token: pageToken, include_voided: includeVoided ? 'true' : null })}`),
	get: (id: string): Promise<Loan> => request('GET', `${LOANS}/${id}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; kiriman ulang tidak mencatat pinjaman dua kali. */
	create: (draft: LoanDraft, idempotencyKey: string): Promise<Loan> => request('POST', LOANS, draft, idempotent(idempotencyKey)),
	void: (id: string): Promise<Loan> => request('POST', `${LOANS}/${id}:void`),
	payments: (id: string): Promise<{ payments: LoanPayment[] }> => request('GET', `${LOANS}/${id}/payments`),
	pay: (id: string, draft: LoanPaymentDraft, idempotencyKey: string): Promise<LoanPayment> => request('POST', `${LOANS}/${id}/payments`, draft, idempotent(idempotencyKey)),
	voidPayment: (id: string, paymentId: string): Promise<LoanPayment> => request('POST', `${LOANS}/${id}/payments/${paymentId}:void`)
};
