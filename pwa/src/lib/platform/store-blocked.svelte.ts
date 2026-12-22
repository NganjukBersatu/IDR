/** Kode yang berarti seluruh toko tidak bisa dipakai, bukan satu permintaan yang gagal. */
export type StoreBlockCode = 'STORE_SUSPENDED' | 'STORE_UNKNOWN';

function blockCode(code: string | null): StoreBlockCode | null {
	return code === 'STORE_SUSPENDED' || code === 'STORE_UNKNOWN' ? code : null;
}

/** Toko terblokir yang diketahui dari jawaban API; root layout lalu mengganti seluruh aplikasi dengan satu layar penjelasan. */
class StoreBlocked {
	code = $state<StoreBlockCode | null>(null);

	observe(code: string | null): void {
		const blocking = blockCode(code);
		if (blocking !== null) this.code = blocking;
	}
}

export const storeBlocked = new StoreBlocked();
