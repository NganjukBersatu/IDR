import { request } from '../api';
import { query } from '../ledger/api';

export type Receipt = { id: string; outlet_id: string; cash_account_id: string; income_account_id: string; received_on: string; amount: string; description: string; voided: boolean };
export type ReceiptDraft = { replaces_id?: string; outlet_id: string; cash_account_id: string; income_account_id: string; received_on: string; amount: string; description: string };
export type Choice = { id: string; name: string };
export type ReceiptChoices = { cash_accounts: Choice[]; income_accounts: Choice[] };

const RECEIPTS = '/other-receipts';

export const otherReceiptsApi = {
	list: (outletId: string | null, pageToken: string | null, includeVoided = false): Promise<{ receipts: Receipt[]; next_page_token: string }> =>
		request('GET', `${RECEIPTS}?${query({ outlet_id: outletId, page_token: pageToken, include_voided: includeVoided ? 'true' : null })}`),
	get: (id: string): Promise<Receipt> => request('GET', `${RECEIPTS}/${id}`),
	choices: (): Promise<ReceiptChoices> => request('GET', `${RECEIPTS}/choices`),
	/** Akun pendapatan yang terakhir dipakai untuk keterangan yang sama; kosong bila belum pernah. */
	suggestion: (description: string): Promise<{ income_account_id: string | null }> => request('GET', `${RECEIPTS}/suggestion?${query({ description })}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; kiriman ulang tidak mencatat dua kali. */
	create: (draft: ReceiptDraft, idempotencyKey: string): Promise<Receipt> => request('POST', RECEIPTS, draft, { 'Idempotency-Key': idempotencyKey }),
	void: (id: string): Promise<Receipt> => request('POST', `${RECEIPTS}/${id}:void`)
};
