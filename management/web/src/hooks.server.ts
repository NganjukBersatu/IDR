import type { Handle, ServerInit } from '@sveltejs/kit';
import { dev } from '$app/environment';
import { env } from '$env/dynamic/private';
import { withBrand } from '$lib/brand/brand-page';
import { COLOR_MODE_COOKIE, colorModeOf, pageMode } from '$lib/brand/color-mode';
import { brandImageOrigin, withImageOrigin } from '$lib/security/image-origins.server';
import type { Brand } from '$lib/brand/brand';
import { brandImages } from '$mgmt/client-brand-images';
import { platformBrand, SESSION_COOKIE, sessionBrand } from '$mgmt/brand.server';

const API_PREFIX = '/api/';
const HEALTH_PATH = '/health';
const DEV_API = 'http://127.0.0.1:8040';
const UNAVAILABLE_STATUS = 503;
const RETRY_AFTER_SECONDS = '5';
const STRIPPED_RESPONSE_HEADERS = ['content-encoding', 'content-length', 'transfer-encoding', 'connection'];
const PAGE_HEADERS: Record<string, string> = {
	'x-content-type-options': 'nosniff',
	'referrer-policy': 'strict-origin-when-cross-origin',
	'permissions-policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()',
	'cross-origin-opener-policy': 'same-origin'
};
const HSTS = 'max-age=63072000; includeSubDomains';
const POLICY_HEADER = 'content-security-policy';

let brand: Brand;

export const init: ServerInit = () => {
	brand = platformBrand();
	const brandImages = brandImageOrigin(env.BRAND_ASSET_BASE_URL);
	if (brandImages && 'problem' in brandImages) console.error(brandImages.problem);
};

function apiBase(): string {
	return (env.MANAGEMENT_API_URL || (dev ? DEV_API : '')).replace(/\/+$/, '');
}

function secured(response: Response, request: Request, url: URL): Response {
	for (const [name, value] of Object.entries(PAGE_HEADERS)) {
		if (!response.headers.has(name)) response.headers.set(name, value);
	}
	const forwarded = request.headers.get('x-forwarded-proto')?.split(',')[0]?.trim();
	if ((url.protocol === 'https:' || forwarded === 'https') && !response.headers.has('strict-transport-security')) response.headers.set('strict-transport-security', HSTS);
	if (!response.headers.has('cache-control') && response.headers.get('content-type')?.startsWith('text/html')) response.headers.set('cache-control', 'no-cache');
	// Logo dan ikon toko datang dari penyimpanan aset; asalnya satu-satunya asal gambar di luar asal sendiri.
	const brandImages = brandImageOrigin(env.BRAND_ASSET_BASE_URL);
	const policy = response.headers.get(POLICY_HEADER);
	if (policy && brandImages && 'origin' in brandImages) response.headers.set(POLICY_HEADER, withImageOrigin(policy, brandImages.origin));
	return response;
}

function unavailable(): Response {
	return Response.json({ code: 'UNAVAILABLE' }, { status: UNAVAILABLE_STATUS, headers: { 'cache-control': 'no-store', 'retry-after': RETRY_AFTER_SECONDS } });
}

/** Halaman diberi palet toko tempat sesi masuk (merek platform bila belum ada); /api diteruskan apa adanya ke API Management, termasuk cookie sesi dan Sec-Fetch-Site untuk penjaga tulis lintas situs. */
export const handle: Handle = async ({ event, resolve }) => {
	if (event.url.pathname === HEALTH_PATH) return new Response('ok', { headers: { 'cache-control': 'no-store' } });
	if (!event.url.pathname.startsWith(API_PREFIX)) {
		const sessionToken = event.cookies.get(SESSION_COOKIE);
		const base = apiBase();
		const pageBrand = (sessionToken && base ? await sessionBrand(base, sessionToken) : null) ?? brand;
		event.locals.brand = pageBrand;
		const mode = pageMode(pageBrand, colorModeOf(event.cookies.get(COLOR_MODE_COOKIE)));
		const response = await resolve(event, { transformPageChunk: ({ html }) => withBrand(html, { ...pageBrand, icon_url: brandImages(pageBrand).icon }, mode) });
		return secured(response, event.request, event.url);
	}
	const base = apiBase();
	if (!base) {
		console.error('MANAGEMENT_API_URL belum diatur di server web Management.');
		return unavailable();
	}
	const headers = new Headers(event.request.headers);
	headers.delete('host');
	headers.set('x-forwarded-host', event.url.host);
	headers.set('x-forwarded-proto', event.url.protocol.replace(':', ''));
	const init: RequestInit & { duplex?: 'half' } = { method: event.request.method, headers, redirect: 'manual', signal: event.request.signal };
	if (event.request.method !== 'GET' && event.request.method !== 'HEAD') {
		init.body = event.request.body;
		init.duplex = 'half';
	}
	try {
		const upstream = await fetch(`${base}/${event.url.pathname.slice(API_PREFIX.length)}${event.url.search}`, init);
		const responseHeaders = new Headers(upstream.headers);
		for (const name of STRIPPED_RESPONSE_HEADERS) responseHeaders.delete(name);
		return new Response(upstream.body, { status: upstream.status, statusText: upstream.statusText, headers: responseHeaders });
	} catch (error) {
		if (event.request.signal.aborted) return new Response(null, { status: 499 });
		console.error(`Penerus API Management gagal ke ${base}:`, error);
		return unavailable();
	}
};
