import { request } from '../api';
import { query } from '../ledger/api';

export type MovementKind = 'deposit' | 'drawing';
export type CapitalMovement = { id: string; kind: MovementKind; outlet_id: string; cash_account_id: string; moved_on: string; amount: string; description: string; voided: boolean };
export type MovementDraft = { replaces_id?: string; kind: MovementKind; outlet_id: string; cash_account_id: string; moved_on: string; amount: string; description: string };

const MOVEMENTS = '/capital-movements';

export const capitalApi = {
	list: (outletId: string | null, pageToken: string | null, includeVoided = false): Promise<{ movements: CapitalMovement[]; next_page_token: string }> =>
		request('GET', `${MOVEMENTS}?${query({ outlet_id: outletId, page_token: pageToken, include_voided: includeVoided ? 'true' : null })}`),
	get: (id: string): Promise<CapitalMovement> => request('GET', `${MOVEMENTS}/${id}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; kiriman ulang tidak mencatat dua kali. */
	create: (draft: MovementDraft, idempotencyKey: string): Promise<CapitalMovement> => request('POST', MOVEMENTS, draft, { 'Idempotency-Key': idempotencyKey }),
	void: (id: string): Promise<CapitalMovement> => request('POST', `${MOVEMENTS}/${id}:void`)
};
