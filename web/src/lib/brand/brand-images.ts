import buildLogo from '$lib/assets/logo/brand-logo.png';
import buildLogoDark from '$lib/assets/logo/brand-logo-dark.png';
import buildStorefront from '$lib/assets/photo/storefront.webp';
import { version } from '$app/environment';
import type { Brand } from './brand';

/** Ikon di static/ beralamat tetap; versi build di alamatnya membuat peramban mengambil ikon baru setiap rilis, karena peramban menyimpan favicon terpisah dari cache biasa. */
export const BUILD_ICON = `/favicon.png?v=${version}`;

/** Logo toko dari penyimpanan bila sudah diunggah; selain itu logo bawaan build. */
export function logoSource(brand: Brand): string {
	return brand.logo_url ?? buildLogo;
}

/** Logo untuk mode gelap: logo unggahan dipakai di kedua mode, logo bawaan build punya versi terangnya sendiri. */
export function darkLogoSource(brand: Brand): string {
	return brand.logo_url ?? buildLogoDark;
}

/** Ikon aplikasi (persegi) untuk tempat seukuran ikon; logo tidak dipakai di sana karena bentuknya bebas. */
export function iconSource(brand: Brand): string {
	return brand.icon_url ?? BUILD_ICON;
}

/** Foto depan toko untuk halaman masuk; selain itu foto bawaan build. */
export function storefrontSource(brand: Brand): string {
	return brand.storefront_url ?? buildStorefront;
}
