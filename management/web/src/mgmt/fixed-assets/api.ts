import { request } from '../api';
import { query } from '../ledger/api';

export type AssetCategory = 'equipment' | 'furniture' | 'renovation' | 'building' | 'vehicle' | 'other';
export type FixedAsset = {
	id: string;
	outlet_id: string;
	name: string;
	category: AssetCategory;
	acquisition: 'purchase' | 'opening';
	cost: string;
	salvage_value: string;
	useful_life_months: number;
	in_service_on: string;
	cash_account_id: string | null;
	accumulated_depreciation: string;
	accumulated_before: string;
	book_value: string;
	monthly_depreciation: string;
	disposed_on: string | null;
	disposal_proceeds: string | null;
	voided: boolean;
	etag: string;
};
export type AssetDraft = {
	outlet_id: string;
	name: string;
	category: AssetCategory;
	cost: string;
	salvage_value: string;
	useful_life_months: number;
	in_service_on: string;
	cash_account_id: string | null;
	accumulated_before: string;
	replaces_id?: string;
};
export type AssetDisposal = { disposed_on: string; proceeds: string; cash_account_id: string | null };

const ASSETS = '/fixed-assets';
const ifMatch = (etag: string): Record<string, string> => ({ 'If-Match': etag });

export const fixedAssetsApi = {
	list: (outletId: string | null, pageToken: string | null, includeVoided = false): Promise<{ assets: FixedAsset[]; next_page_token: string }> =>
		request('GET', `${ASSETS}?${query({ outlet_id: outletId, page_token: pageToken, include_voided: includeVoided ? 'true' : null })}`),
	get: (id: string): Promise<FixedAsset> => request('GET', `${ASSETS}/${id}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; kiriman ulang tidak mencatat aset dua kali. */
	create: (draft: AssetDraft, idempotencyKey: string): Promise<FixedAsset> => request('POST', ASSETS, draft, { 'Idempotency-Key': idempotencyKey }),
	dispose: (id: string, etag: string, disposal: AssetDisposal): Promise<FixedAsset> => request('POST', `${ASSETS}/${id}:dispose`, disposal, ifMatch(etag)),
	void: (id: string, etag: string): Promise<FixedAsset> => request('POST', `${ASSETS}/${id}:void`, undefined, ifMatch(etag))
};
