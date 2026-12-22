import { browser } from '$app/environment';
import type { Brand } from './brand';

/** Mode tampilan pilihan akun; sumbernya akun di server, cookie hanya cermin supaya halaman pertama sudah memakai mode itu. */
export type ColorMode = 'light' | 'dark';

export const COLOR_MODE_COOKIE = 'color_mode';
const COOKIE_MAX_AGE_SECONDS = 31_536_000;

/** Nilai apa pun selain "dark" dibaca sebagai terang, karena terang adalah bawaan. */
export function colorModeOf(value: string | null | undefined): ColorMode {
	return value === 'dark' ? 'dark' : 'light';
}

/** Gelap hanya bila toko punya palet gelap; akun yang memilih gelap di toko tanpa palet gelap tetap terang. */
export function pageMode(brand: Brand, chosen: ColorMode): ColorMode {
	return brand.dark_colors && chosen === 'dark' ? 'dark' : 'light';
}

/** Memasang mode pada halaman yang terbuka dan menyimpannya di cookie untuk pemuatan berikutnya di peramban ini. */
export function applyColorMode(chosen: ColorMode): void {
	if (!browser) return;
	const root = document.documentElement;
	const mode: ColorMode = root.dataset.darkPalette === 'true' && chosen === 'dark' ? 'dark' : 'light';
	root.dataset.mode = mode;
	document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', mode);
	// Warna bilah peramban mengikuti warna utama palet yang baru dipasang, sama dengan yang diisi server di app.html.
	const primary = getComputedStyle(root).getPropertyValue('--brand-primary').trim();
	if (primary) document.querySelector('meta[name="theme-color"]')?.setAttribute('content', primary);
	const secure = location.protocol === 'https:' ? '; Secure' : '';
	document.cookie = `${COLOR_MODE_COOKIE}=${chosen}; Path=/; Max-Age=${COOKIE_MAX_AGE_SECONDS}; SameSite=Lax${secure}`;
}
