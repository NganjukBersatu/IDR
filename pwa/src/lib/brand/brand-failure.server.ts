import type { Brand } from './brand';
import { BrandUnavailableError, StoreSuspendedError, StoreUnknownError, type BrandSource } from './brand-source.server';

const NOT_FOUND = 404;
const FORBIDDEN = 403;
const UNAVAILABLE = 503;
const RETRY_AFTER_SECONDS = '30';

export type FailureText = { unknownHost: string; suspended: string; unavailable: string };

// Halaman netral tanpa merek: dipakai justru ketika merek toko tidak diketahui, jadi warnanya warna sistem peramban, bukan token merek.
function plainPage(sentence: string, status: number, headers: Record<string, string> = {}): Response {
	const html = `<!doctype html><html lang="id"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /><meta name="color-scheme" content="light" /><title>${sentence}</title></head><body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:Canvas;color:CanvasText;font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"><main role="alert" style="max-width:360px;padding:24px;box-sizing:border-box;text-align:center"><p style="margin:0;font-size:16px;line-height:24px">${sentence}</p></main></body></html>`;
	return new Response(html, { status, headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', ...headers } });
}

/** Merek toko host ini, atau halaman yang menjelaskan kenapa halaman tidak bisa dibuka; kalimatnya kalimat tetap dari sumber teks. */
export async function brandOrFailure(source: BrandSource, host: string, text: FailureText): Promise<Brand | Response> {
	try {
		return await source.forHost(host);
	} catch (error) {
		if (error instanceof StoreUnknownError) return plainPage(text.unknownHost, NOT_FOUND);
		if (error instanceof StoreSuspendedError) return plainPage(text.suspended, FORBIDDEN);
		if (!(error instanceof BrandUnavailableError)) throw error;
		console.error('Merek toko tidak dapat dibaca dari backend:', error, error.cause);
		return plainPage(text.unavailable, UNAVAILABLE, { 'retry-after': RETRY_AFTER_SECONDS });
	}
}
