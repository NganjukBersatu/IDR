/** Tugas yang belum selesai dan tenggatnya sudah lewat; satu aturan untuk Beranda dan halaman Tugas, sama dengan isLate di web. [nowEpochSeconds] diambil pemanggil dari ServerClock supaya fungsi ini tetap murni. */
export function isOverdue(dueEpochSeconds: number | null, done: boolean, nowEpochSeconds: number): boolean {
	return !done && dueEpochSeconds !== null && dueEpochSeconds < nowEpochSeconds;
}
