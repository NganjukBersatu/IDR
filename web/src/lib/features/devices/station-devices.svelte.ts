import { api } from '$lib/api';
import { REGISTERED } from './sections';

/** Apakah cabang yang dilihat punya perangkat Mode Station terdaftar; kosong (null) selama belum diketahui. */
class StationDevices {
	present = $state<boolean | null>(null);

	async refresh(): Promise<void> {
		try {
			const devices = await api.devices.list();
			this.present = devices.some((device) => device.mode === 'station' && device.status === REGISTERED);
		} catch {
			// Gagal dibaca berarti menu tetap tampil, supaya akun tanpa akses Perangkat tidak kehilangan menu.
			this.present = null;
		}
	}
}

export const stationDevices = new StationDevices();
