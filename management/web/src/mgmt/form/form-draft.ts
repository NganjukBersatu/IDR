const drafts = new Map<string, Record<string, string>>();

/** Menyimpan isian form di memori klien selama pengguna pindah ke halaman lain; hilang bila halaman dimuat ulang. */
export function keepDraft(path: string, values: Record<string, string>): void {
	drafts.set(path, values);
}

/** Mengambil dan menghapus isian tersimpan; hanya dipanggil bila pengguna kembali lewat tautan "kembali". */
export function takeDraft(path: string, resumed: boolean): Record<string, string> {
	const found = resumed ? drafts.get(path) : undefined;
	drafts.delete(path);
	return found ?? {};
}

/** Tujuan kembali hanya halaman di aplikasi ini; alamat luar atau tanpa garis miring awal ditolak. */
export function safeReturnPath(value: string | null): string | null {
	return value !== null && /^\/[a-z0-9][a-z0-9/-]*$/.test(value) ? value : null;
}

export const resumeFlag = 'lanjut';

/** Kunci isian yang menandai catatan lama yang sedang diperbaiki. */
export const replacesKey = 'replacesId';
