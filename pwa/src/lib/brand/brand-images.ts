import { version } from '$app/environment';
import type { Brand } from './brand';
import { shownMode } from './shown-mode.svelte';

/** Berkas bawaan build di static/, dipakai selama toko belum mengunggah gambarnya sendiri. */
export const BUILD_LOGO = '/brand-logo.png';
/** Logo bawaan untuk mode gelap; logo unggahan toko dipakai di kedua mode. */
const BUILD_LOGO_DARK = '/brand-logo-dark.png';
/** Ikon di static/ beralamat tetap; versi build di alamatnya membuat peramban mengambil ikon baru setiap rilis, karena peramban menyimpan favicon terpisah dari cache biasa. */
const BUILD_ICON = `/icon-192.png?v=${version}`;
const BUILD_TOUCH_ICON = `/apple-touch-icon.png?v=${version}`;

export function logoSource(brand: Brand): string {
	if (brand.logo_url) return brand.logo_url;
	return shownMode.value === 'dark' && brand.dark_colors ? BUILD_LOGO_DARK : BUILD_LOGO;
}

export function iconSource(brand: Brand): string {
	return brand.icon_url ?? BUILD_ICON;
}

export function touchIconSource(brand: Brand): string {
	return brand.icon_url ?? BUILD_TOUCH_ICON;
}
