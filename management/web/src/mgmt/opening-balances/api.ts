import { request } from '../api';

export type BalanceLine = { outlet_id: string; account_id: string; amount: string };
export type OpeningBalances = { opening_on: string | null; date_follows_cashier: boolean; lines: BalanceLine[]; etag: string };
export type OpeningBalancesDraft = { opening_on: string | null; lines: BalanceLine[] };

const PATH = '/opening-balances';

export const openingBalancesApi = {
	get: (): Promise<OpeningBalances> => request('GET', PATH),
	/** Simpan pertama tanpa If-Match; simpan berikutnya menyebut versi yang dilihat layar. */
	save: (draft: OpeningBalancesDraft, etag: string): Promise<OpeningBalances> => request('PUT', PATH, draft, etag ? { 'If-Match': etag } : {})
};
