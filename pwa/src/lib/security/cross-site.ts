/**
 * Satu pintu penjaga kiriman lintas situs, menggantikan pemeriksaan asal bawaan SvelteKit (csrf.trustedOrigins ['*'] di konfigurasi kit).
 *
 * Bawaan SvelteKit menolak setiap kiriman form tanpa header Origin, termasuk aplikasi Android yang memanggil /api tanpa peramban.
 * Di sini: Origin yang ada wajib sama dengan asal halaman; tanpa Origin hanya boleh bila tidak membawa cookie, karena tanpa cookie
 * tidak ada kredensial yang bisa dipakai situs lain (token Bearer tidak pernah dikirim peramban secara otomatis).
 */
const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

export function isForeignWrite(request: Request, origin: string): boolean {
	if (SAFE_METHODS.has(request.method)) return false;
	const sent = request.headers.get('origin');
	if (sent !== null) return sent !== origin;
	return request.headers.has('cookie');
}
