import { browser } from '$app/environment';
import type { Brand } from './brand';
import { shownMode } from './shown-mode.svelte';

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
	shownMode.value = mode;
	document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', mode);
	// Bilah status iPhone mengikuti latar mode yang baru tanpa menunggu muat ulang.
	const background = getComputedStyle(root).getPropertyValue('--brand-soft').trim();
	if (background) document.querySelector('meta[name="theme-color"]')?.setAttribute('content', background);
	const secure = location.protocol === 'https:' ? '; Secure' : '';
	document.cookie = `${COLOR_MODE_COOKIE}=${chosen}; Path=/; Max-Age=${COOKIE_MAX_AGE_SECONDS}; SameSite=Lax${secure}`;
}
