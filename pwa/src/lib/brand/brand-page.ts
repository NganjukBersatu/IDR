import type { Brand } from './brand';
import type { ColorMode } from './color-mode';
import { iconSource, touchIconSource } from './brand-images';

const HTML_ESCAPES: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** Teks merek yang disisipkan ke HTML buatan server; nama dari data tidak pernah masuk mentah. */
export function escapeHtml(value: string): string {
	return value.replace(/[&<>"']/g, (character) => HTML_ESCAPES[character] ?? character);
}

/** Mengisi tempat merek di app.html dengan merek toko permintaan ini dan mode tampilan yang dipakai halaman. */
export function withBrand(html: string, brand: Brand, mode: ColorMode): string {
	const colors = mode === 'dark' && brand.dark_colors ? brand.dark_colors : brand.colors;
	return html
		.replace('%brand.name%', escapeHtml(brand.name))
		.replace('%brand.short_name%', escapeHtml(brand.short_name))
		.replace('%brand.theme_color%', colors.soft)
		.replace('%brand.dark_palette%', brand.dark_colors ? 'true' : 'false')
		.replaceAll('%brand.mode%', mode)
		.replace('%brand.icon%', escapeHtml(iconSource(brand)))
		.replace('%brand.touch_icon%', escapeHtml(touchIconSource(brand)));
}
