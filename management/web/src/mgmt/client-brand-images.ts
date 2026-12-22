import type { Brand } from '$lib/brand/brand';
import { darkLogoSource, iconSource, logoSource } from '$lib/brand/brand-images';

export type BrandImages = { readonly logo: string; readonly logoDark: string; readonly icon: string };

type ClientImages = { logo?: string; logoDark?: string; icon?: string };

// Vite mengurai glob secara statis, jadi opsinya harus objek literal di setiap panggilan. Folder clients berada di akar repo; di build tanpa folder itu hasil glob kosong dan semua merek memakai gambar build.
const LOGOS = import.meta.glob<string>('../../../../clients/*/files/web/src/lib/assets/logo/brand-logo.png', { eager: true, query: '?url', import: 'default' });
const DARK_LOGOS = import.meta.glob<string>('../../../../clients/*/files/web/src/lib/assets/logo/brand-logo-dark.png', { eager: true, query: '?url', import: 'default' });
const ICONS = import.meta.glob<string>('../../../../clients/*/files/web/static/favicon.png', { eager: true, query: '?url', import: 'default' });
const CLIENT_OF_PATH = /clients\/([a-z][a-z0-9]*)\/files\//;

function byClient(files: Record<string, string>, field: keyof ClientImages, into: Map<string, ClientImages>): void {
	for (const [path, url] of Object.entries(files)) {
		const slug = CLIENT_OF_PATH.exec(path)?.[1];
		if (slug) into.set(slug, { ...into.get(slug), [field]: url });
	}
}

const CLIENTS = new Map<string, ClientImages>();
byClient(LOGOS, 'logo', CLIENTS);
byClient(DARK_LOGOS, 'logoDark', CLIENTS);
byClient(ICONS, 'icon', CLIENTS);

/**
 * Gambar merek untuk sidebar dan ikon tab, satu urutan: alamat dari toko, lalu gambar klien untuk slug merek (dicari di peta, bukan disusun jadi path),
 * lalu gambar build. Klien tanpa logo gelap memakai logo terangnya.
 */
export function brandImages(brand: Brand): BrandImages {
	const client = CLIENTS.get(brand.slug);
	return {
		logo: brand.logo_url ?? client?.logo ?? logoSource(brand),
		logoDark: brand.logo_url ?? client?.logoDark ?? client?.logo ?? darkLogoSource(brand),
		icon: brand.icon_url ?? client?.icon ?? iconSource(brand)
	};
}
