import { managementApi } from '$mgmt/api';

// shortcut: paling banyak 200 langkah per toko (sekitar 50 tahun riwayat), sisanya lewat tekan berikutnya.
const STEP_LIMIT = 200;

/** Server mengambil data per langkah; dipanggil sampai selesai, satu toko demi satu toko. */
export async function syncStores(linkIds: string[]): Promise<void> {
	for (const linkId of linkIds) {
		for (let step = 0; step < STEP_LIMIT; step++) {
			if ((await managementApi.syncStore(linkId)).done) break;
		}
	}
}
