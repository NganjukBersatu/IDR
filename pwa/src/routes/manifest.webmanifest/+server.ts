import { brandResponse } from '$lib/brand/brand-response.server';
import { t } from '$lib/text/t';
import type { RequestHandler } from './$types';

const BUILD_ICONS = [
	{ src: '/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
	{ src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
	{ src: '/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' }
];

// Ikon toko berupa PNG persegi minimal 512 px (diperiksa backend saat unggah); tanpa versi maskable, jadi entri maskable bawaan build tidak dipakai.
function icons(iconUrl: string | null): object[] {
	if (iconUrl === null) return BUILD_ICONS;
	return ['192x192', '512x512'].map((sizes) => ({ src: iconUrl, sizes, type: 'image/png', purpose: 'any' }));
}

export const GET: RequestHandler = ({ locals, request }) => {
	const { brand } = locals;
	const manifest = {
		name: brand.name,
		short_name: brand.short_name,
		description: t('web_manifest_description', brand.name),
		lang: 'id',
		start_url: '/',
		scope: '/',
		display: 'standalone',
		orientation: 'portrait',
		background_color: brand.colors.soft,
		theme_color: brand.colors.soft,
		icons: icons(brand.icon_url)
	};
	return brandResponse(request, JSON.stringify(manifest), 'application/manifest+json');
};
