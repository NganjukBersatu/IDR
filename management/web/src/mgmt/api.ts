import type { ExportFormat } from '$lib/export/table';
import { ApiError } from '$lib/api/http';
import { errorText } from '$lib/text/errors';
import { managementErrorText } from './text';

const BASE_URL = '/api/v1';
const NO_CONTENT = 204;
const OFFLINE_STATUS = 0;

export type Business = { id: string; name: string };
/** Akun kasir toko; `store` hanya diisi bila satu alamat Management dipakai beberapa toko. */
export type Credentials = { username: string; password: string; remember: boolean; store: string | null; admin_url: string | null };
export type EntryChoice = { choice_token: string; store_name: string };
/** Toko belum tertaut: sesi sudah dimulai tanpa usaha aktif, pengguna memilih usaha tujuan. */
export type LinkOffer = { link_token: string; store_name: string; businesses: Business[] };
export type StoreOutlet = { id: string; name: string };
export type LinkedStore = { id: string; name: string; outlets: StoreOutlet[]; linked_at: string; linked: boolean; store: string; last_success_at: string | null; failing: boolean; following: boolean };
export type Outlet = { id: string; name: string };
export type Me = {
	account_id: string;
	display_name: string;
	businesses: Business[];
	active_business_id: string | null;
	permissions: string[];
	outlets: Outlet[];
	all_outlets: boolean;
	/** Alamat web admin kasir usaha aktif; kosong bila belum pernah masuk lewat web admin. */
	pos_admin_url: string | null;
	store_brand: Record<string, unknown> | null;
	books_start_on: string | null;
};

type ErrorBody = { code?: unknown; detail?: unknown; request_id?: unknown; fields?: unknown };

async function failure(response: Response): Promise<ApiError> {
	const body = (await response.json().catch(() => ({}))) as ErrorBody;
	const code = typeof body.code === 'string' ? body.code : null;
	const sentence = (code && managementErrorText[code]) || (typeof body.detail === 'string' ? body.detail : null);
	const retry = Number.parseInt(response.headers.get('retry-after') ?? '', 10);
	return new ApiError(response.status, sentence ?? errorText.unknown, {
		code,
		requestId: typeof body.request_id === 'string' ? body.request_id : response.headers.get('x-request-id'),
		retryAfterSeconds: Number.isFinite(retry) ? retry : null,
		serverMessage: sentence,
		fieldErrors: body.fields && typeof body.fields === 'object' ? (body.fields as Record<string, string>) : {}
	});
}

/** Satu pintu panggilan API Management: cookie sesi ikut otomatis, error menjadi ApiError yang dibaca userMessage web admin. */
export async function request<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
	let response: Response;
	try {
		response = await fetch(`${BASE_URL}${path}`, {
			method,
			credentials: 'same-origin',
			headers: body === undefined ? headers : { 'Content-Type': 'application/json', ...headers },
			body: body === undefined ? undefined : JSON.stringify(body)
		});
	} catch {
		throw new ApiError(OFFLINE_STATUS, errorText.codes['OFFLINE'] ?? errorText.unknown, { code: 'OFFLINE' });
	}
	if (!response.ok) throw await failure(response);
	if (response.status === NO_CONTENT) return undefined as T; // Rute 204 dipanggil dengan T = void.
	return (await response.json()) as T; // Bentuk jawaban dijaga kontrak API Management.
}

/** Mengunduh berkas dari API dalam format yang dipilih; nama berkas diambil dari header Content-Disposition. */
export async function download(path: string, fileFormat: ExportFormat): Promise<{ blob: Blob; filename: string }> {
	let response: Response;
	try {
		response = await fetch(`${BASE_URL}${path}${path.includes('?') ? '&' : '?'}file_format=${fileFormat}`, { credentials: 'same-origin' });
	} catch {
		throw new ApiError(OFFLINE_STATUS, errorText.codes['OFFLINE'] ?? errorText.unknown, { code: 'OFFLINE' });
	}
	if (!response.ok) throw await failure(response);
	const named = /filename="([^"]+)"/.exec(response.headers.get('content-disposition') ?? '');
	return { blob: await response.blob(), filename: named?.[1] ?? `laporan.${fileFormat}` };
}

export const managementApi = {
	/** undefined berarti sudah masuk; selainnya pengguna memilih tambah ke akun yang sedang masuk atau terpisah, atau memilih usaha tujuan bagi toko yang belum tertaut. */
	startSession: (credentials: Credentials): Promise<EntryChoice | LinkOffer | undefined> => request<EntryChoice | LinkOffer | undefined>('POST', '/session', credentials),
	answerChoice: (token: string, attach: boolean): Promise<LinkOffer | undefined> => request<LinkOffer | undefined>('POST', '/session/choice', { token, attach }),
	linkStore: (token: string, target: { businessId: string } | { newName: string }): Promise<void> =>
		request<void>('POST', '/session/link', { token, business_id: 'businessId' in target ? target.businessId : null, new_name: 'newName' in target ? target.newName : null }),
	endSession: (): Promise<void> => request<void>('DELETE', '/session'),
	me: (): Promise<Me> => request<Me>('GET', '/me'),
	switchBusiness: (businessId: string): Promise<void> => request<void>('PUT', '/session/business', { business_id: businessId }),
	renameBusiness: (name: string): Promise<{ name: string }> => request('PATCH', '/business', { name }),
	linkedStores: (): Promise<LinkedStore[]> => request('GET', '/business/stores'),
	availableStores: (): Promise<{ store: string; name: string }[]> => request('GET', '/business/stores/available'),
	addStore: (store: string): Promise<{ id: string }> => request('POST', '/business/stores', { store }),
	deleteStore: (linkId: string): Promise<void> => request<void>('DELETE', `/business/stores/${linkId}`),
	syncStore: (linkId: string): Promise<{ done: boolean }> => request('POST', `/business/stores/${linkId}:sync`),
	unlinkStore: (linkId: string): Promise<void> => request<void>('POST', `/business/stores/${linkId}:unlink`)
};
