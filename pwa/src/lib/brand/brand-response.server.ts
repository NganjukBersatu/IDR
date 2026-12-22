/** Berkas merek per host: selalu diperiksa ulang lewat ETag, supaya merek yang berubah langsung terpakai tanpa mengunduh ulang yang sama. */
export async function brandResponse(request: Request, body: string, contentType: string): Promise<Response> {
	const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(body)));
	const etag = `"${Array.from(digest, (byte) => byte.toString(16).padStart(2, '0')).join('')}"`;
	const headers = { 'content-type': contentType, 'cache-control': 'no-cache', etag };
	const known = request.headers.get('if-none-match')?.split(',').map((tag) => tag.trim().replace(/^W\//, '')) ?? [];
	if (known.includes(etag)) return new Response(null, { status: 304, headers });
	return new Response(body, { headers });
}
