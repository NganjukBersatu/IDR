import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { env } from '$env/dynamic/private';
import { BRAND_COLOR_KEYS, BrandError, parseBrand, type Brand } from '$lib/brand/brand';

// Merek diambil dari jawaban copier di akar repo, satu sumber dengan web admin dan aplikasinya.
const DEFAULT_ANSWERS = '../../.copier-answers.yml';
const LINE = /^([a-z_]+):\s*"?([^"#\n]*?)"?\s*(?:#.*)?$/;
export const SESSION_COOKIE = '__Host-mgmt_session';
const ME_PATH = '/v1/me';
const ME_TIMEOUT_MILLIS = 3_000;
const UNAUTHENTICATED = 401;
const ASSET_URL_MAX_LENGTH = 2000;
const ASSET_KEYS = ['logo_url', 'icon_url'] as const;

function answers(path: string): Record<string, string> {
	const found: Record<string, string> = {};
	for (const line of readFileSync(path, 'utf-8').split(/\r?\n/)) {
		const match = LINE.exec(line.trim());
		if (match?.[1] && match[2] !== undefined) found[match[1]] = match[2].trim();
	}
	return found;
}

function palette(source: Record<string, string>, prefix: string): Record<string, string> | null {
	const colors = Object.fromEntries(BRAND_COLOR_KEYS.map((key) => [key, `#${source[`${prefix}${key}`] ?? ''}`]));
	return Object.values(colors).every((color) => color.length === 7) ? colors : null;
}

/** Satu-satunya tempat gambar toko dinormalkan: kunci yang hilang (baris lama) atau alamat tidak sah jadi null, sehingga palet toko tidak ikut terbuang. */
function withSafeAssets(stored: object): Record<string, unknown> {
	const brand: Record<string, unknown> = { ...stored, storefront_url: null };
	for (const key of ASSET_KEYS) {
		const value = brand[key];
		if (value === undefined || value === null) {
			brand[key] = null;
			continue;
		}
		const valid = typeof value === 'string' && value.length <= ASSET_URL_MAX_LENGTH && URL.canParse(value) && new URL(value).protocol === 'https:';
		if (!valid) {
			console.warn(`Alamat ${key} merek toko tidak sah, gambar bawaan dipakai.`);
			brand[key] = null;
		}
	}
	return brand;
}

/**
 * Merek toko tempat sesi ini masuk, dari /me API Management; null bila sesi tidak ada, belum punya palet, atau jawabannya tidak sah,
 * dan pemanggil memakai merek platform. Logo dan ikon toko ikut; asal gambarnya diizinkan CSP lewat BRAND_ASSET_BASE_URL, dan foto depan tidak dibawa.
 */
export async function sessionBrand(apiBase: string, sessionToken: string): Promise<Brand | null> {
	let response: Response;
	try {
		response = await fetch(`${apiBase}${ME_PATH}`, { headers: { cookie: `${SESSION_COOKIE}=${sessionToken}` }, signal: AbortSignal.timeout(ME_TIMEOUT_MILLIS) });
	} catch (error) {
		console.warn('Merek toko tidak terbaca karena API Management tidak menjawab:', error);
		return null;
	}
	if (response.status === UNAUTHENTICATED) return null;
	if (!response.ok) {
		console.warn(`Merek toko tidak terbaca: API Management menjawab ${response.status}.`);
		return null;
	}
	const body: unknown = await response.json().catch(() => null);
	const stored = typeof body === 'object' && body !== null && 'store_brand' in body ? body.store_brand : null;
	if (typeof stored !== 'object' || stored === null) return null;
	try {
		return parseBrand(withSafeAssets(stored));
	} catch (error) {
		if (!(error instanceof BrandError)) throw error;
		console.warn('Merek toko dari API Management tidak sah, merek platform dipakai:', error.message);
		return null;
	}
}

/** Merek yang dipakai semua halaman Management tanpa sesi toko; gagal dibaca berarti server berhenti saat mulai dengan pesan yang jelas. */
export function platformBrand(): Brand {
	const path = resolve(env.MANAGEMENT_BRAND_ANSWERS || DEFAULT_ANSWERS);
	const source = answers(path);
	return parseBrand({
		name: source['brand_name'],
		short_name: source['brand_short_name'],
		slug: source['brand_slug'],
		storefront_caption: source['brand_storefront_caption'],
		colors: palette(source, 'color_'),
		dark_colors: palette(source, 'color_dark_'),
		logo_url: null,
		icon_url: null,
		storefront_url: null
	});
}
