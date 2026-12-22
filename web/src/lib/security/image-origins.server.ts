/** Asal gambar merek toko (BRAND_ASSET_BASE_URL): satu-satunya asal gambar di luar asal sendiri, disisipkan saat berjalan karena direktif build tetap. */
export function brandImageOrigin(value: string | undefined): { origin: string } | { problem: string } | null {
	if (!value) return null;
	if (!URL.canParse(value) || new URL(value).protocol !== 'https:') return { problem: 'BRAND_ASSET_BASE_URL harus alamat https lengkap.' };
	return { origin: new URL(value).origin };
}

const IMAGE_SOURCES = /(img-src[^;]*)/;

/** img-src ditambah asal gambar merek; media-src (video SOP dari luar) tidak disentuh. */
export function withImageOrigin(policy: string, origin: string): string {
	return policy.replace(IMAGE_SOURCES, `$1 ${origin}`);
}
