import type { ApiError } from './http';

// Kode yang berarti seluruh toko tidak bisa dipakai, bukan satu permintaan yang gagal.
const BLOCKING_CODES: ReadonlySet<string> = new Set(['STORE_SUSPENDED', 'STORE_UNKNOWN']);

/** Toko terblokir yang diketahui dari jawaban API; root layout lalu mengganti seluruh aplikasi dengan satu halaman penjelasan. */
class StoreBlocked {
	error = $state<ApiError | null>(null);

	observe(error: ApiError): void {
		if (error.code !== null && BLOCKING_CODES.has(error.code)) this.error = error;
	}
}

export const storeBlocked = new StoreBlocked();
