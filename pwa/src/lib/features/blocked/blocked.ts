import type { Brand } from '$lib/brand/brand';
import { escapeHtml } from '$lib/brand/brand-page';
import { BUILD_LOGO, logoSource } from '$lib/brand/brand-images';
import { t } from '$lib/text/t';

/** Isi layar penolakan untuk semua perangkat selain iPhone dan iPad, dipakai halaman dari server dan layar cadangan di browser agar keduanya sama. */
export function blockedText(brandName: string): { title: string; body: string } {
	return { title: t('web_blocked_title'), body: t('web_blocked_body', brandName) };
}

// Logo bawaan tetap dilayani untuk perangkat yang ditolak, supaya halaman penolakan tidak tampil tanpa gambar.
export const BLOCKED_LOGO = BUILD_LOGO;

/** Halaman penolakan yang dikirim server sebelum aplikasi termuat; warna dan ukuran mengikuti token app.css. */
export function blockedPageHtml(brand: Brand): string {
	const text = blockedText(escapeHtml(brand.name));
	return `<!doctype html><html lang="id"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /><meta name="theme-color" content="${brand.colors.soft}" /><title>${escapeHtml(brand.name)}</title></head><body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:${brand.colors.soft};color:${brand.colors.ink};font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"><main style="display:flex;flex-direction:column;align-items:center;gap:16px;width:100%;max-width:360px;padding:24px;box-sizing:border-box;text-align:center"><img src="${escapeHtml(logoSource(brand))}" alt="" style="width:144px;height:auto" /><h1 style="margin:0;font-size:26px;line-height:32px;font-weight:700">${text.title}</h1><p style="margin:0;font-size:16px;line-height:22px;color:${brand.colors.muted}">${text.body}</p></main></body></html>`;
}
