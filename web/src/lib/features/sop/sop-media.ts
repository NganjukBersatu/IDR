// Alamat media SOP milik sistem, bentuk yang dibuat backend (sop_media_url); hanya bagian path yang dicocokkan, karena asal backend bisa berbeda per deploy.
const OWN_MEDIA = /\/v2\/sop\/media\/[0-9a-f-]{36}\.[a-z0-9]+(?:[?#].*)?$/i;
const WEB_ADDRESS = /^https?:\/\//i;

/** Gambar dari situs lain yang harus disalin ke media SOP dulu, supaya slide dan pratinjau hanya memuat berkas milik sistem. */
export function needsCopy(url: string): boolean {
	return WEB_ADDRESS.test(url) && !OWN_MEDIA.test(url);
}
