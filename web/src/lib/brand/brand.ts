/** Merek satu toko, dibaca per permintaan; bentuknya sama dengan jawaban merek toko dari backend. */
export const BRAND_COLOR_KEYS = [
	'primary',
	'primary_deep',
	'accent',
	'accent_deep',
	'accent_soft',
	'accent_line',
	'soft',
	'surface',
	'tint',
	'line',
	'page',
	'on_primary',
	'ink',
	'ink_soft',
	'ink_line',
	'muted',
	'chrome',
	'on_chrome'
] as const;

export type BrandColorKey = (typeof BRAND_COLOR_KEYS)[number];

export type Brand = {
	readonly name: string;
	readonly short_name: string;
	readonly slug: string;
	readonly storefront_caption: string;
	readonly colors: Readonly<Record<BrandColorKey, string>>;
	/** Palet mode gelap, atau null bila toko tidak menyediakannya (pilihan mode disembunyikan). */
	readonly dark_colors: Readonly<Record<BrandColorKey, string>> | null;
	readonly logo_url: string | null;
	readonly icon_url: string | null;
	readonly storefront_url: string | null;
};

export class BrandError extends Error {
	override name = 'BrandError';
}

const HEX_COLOR = /^#[0-9a-f]{6}$/;
// shortcut: backend lama (sebelum migrasi b4d6f8a0c2e3) belum mengirim surface; hapus setelah semua backend yang dilayani sudah memakainya.
const ROLLOUT_COLOR_DEFAULTS: Partial<Record<BrandColorKey, string>> = { surface: '#ffffff' };
// shortcut: backend sebelum migrasi c5e7f9a1b3d5 belum mengirim warna bingkai, jadi bingkai memakai warna utama seperti dulu; hapus bersama ROLLOUT_COLOR_DEFAULTS.
const ROLLOUT_COLOR_SOURCES: Partial<Record<BrandColorKey, BrandColorKey>> = { chrome: 'primary', on_chrome: 'on_primary' };
const NAME = /^[A-Za-z0-9][A-Za-z0-9 .-]{1,39}$/;
const SHORT_NAME = /^[A-Za-z0-9][A-Za-z0-9 .-]{0,11}$/;
const SLUG = /^[a-z][a-z0-9]{1,19}$/;
const STOREFRONT_CAPTION = /^[A-Za-z0-9][A-Za-z0-9 .,-]{1,99}$/;
const MAX_URL_LENGTH = 2000;

function record(value: unknown, path: string): Record<string, unknown> {
	if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new BrandError(`${path} is not an object`);
	return Object.fromEntries(Object.entries(value));
}

function text(source: Record<string, unknown>, key: string, pattern: RegExp): string {
	const value = source[key];
	if (typeof value !== 'string' || !pattern.test(value)) throw new BrandError(`brand.${key} is invalid`);
	return value;
}

// Hanya alamat https lengkap, supaya data merek tidak bisa menyisipkan skema lain ke atribut src; bentuk baku URL mengodekan tanda kutip.
function assetUrl(source: Record<string, unknown>, key: string): string | null {
	const value = source[key];
	if (value === null) return null;
	const valid = typeof value === 'string' && value.length <= MAX_URL_LENGTH && URL.canParse(value) && new URL(value).protocol === 'https:';
	if (!valid) throw new BrandError(`brand.${key} is invalid`);
	return new URL(value).href;
}

function palette(value: unknown, path: string): Record<BrandColorKey, string> {
	const sourceColors = record(value, path);
	return Object.fromEntries(
		BRAND_COLOR_KEYS.map((key) => {
			const fallbackKey = ROLLOUT_COLOR_SOURCES[key];
			const color = sourceColors[key] ?? (fallbackKey === undefined ? ROLLOUT_COLOR_DEFAULTS[key] : sourceColors[fallbackKey]);
			const normalized = typeof color === 'string' ? color.toLowerCase() : '';
			if (!HEX_COLOR.test(normalized)) throw new BrandError(`${path}.${key} is invalid`);
			return [key, normalized];
		})
	) as Record<BrandColorKey, string>; // Object.fromEntries kehilangan tipe kunci; setiap kunci BRAND_COLOR_KEYS diisi di atas.
}

/** Memeriksa merek dari sumber tak tepercaya; warna dinormalkan ke huruf kecil sebelum diperiksa. */
export function parseBrand(value: unknown): Brand {
	const source = record(value, 'brand');
	const colors = palette(source['colors'], 'brand.colors');
	// Backend sebelum migrasi b4d6f8a0c2e3 tidak mengirim dark_colors; sama artinya dengan toko tanpa mode gelap.
	const darkSource = source['dark_colors'];
	const darkColors = darkSource === null || darkSource === undefined ? null : palette(darkSource, 'brand.dark_colors');
	return {
		name: text(source, 'name', NAME),
		short_name: text(source, 'short_name', SHORT_NAME),
		slug: text(source, 'slug', SLUG),
		storefront_caption: text(source, 'storefront_caption', STOREFRONT_CAPTION),
		colors,
		dark_colors: darkColors,
		logo_url: assetUrl(source, 'logo_url'),
		icon_url: assetUrl(source, 'icon_url'),
		storefront_url: assetUrl(source, 'storefront_url')
	};
}

function variables(colors: Readonly<Record<BrandColorKey, string>>): string {
	return BRAND_COLOR_KEYS.map((key) => `\t--brand-${key.replaceAll('_', '-')}: ${colors[key]};`).join('\n');
}

/** Variabel --brand-* yang diteruskan token di app.css; mode gelap menimpanya di bawah <html data-mode="dark">. Nilainya sudah lolos parseBrand. */
export function brandStyleSheet(brand: Brand): string {
	const light = `:root {\n${variables(brand.colors)}\n}\n`;
	return brand.dark_colors ? `${light}:root[data-mode='dark'] {\n${variables(brand.dark_colors)}\n}\n` : light;
}
