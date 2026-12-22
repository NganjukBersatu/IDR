import { format } from '$lib/text/format';
import { removalText } from '$mgmt/text';

/** Teks halaman detail data master yang bisa diubah, diarsipkan, dan dipulihkan; bagian yang tidak dipakai dikosongkan. */
export type ManagedTexts = {
	details: string;
	retry: string;
	backToList: string;
	edit?: string;
	archivedBadge?: string;
	archive?: { label: string; title: string; body: string; confirm: string; done: string };
	restore?: { label: string; done: string };
	remove?: { label: string; title: string; body: string; confirm: string; done: string };
};

/** Kumpulan teks baku data master (pemasok, kategori, komponen): ubah, arsipkan, pulihkan. */
export type ArchiveVocabulary = {
	details: string;
	retry: string;
	backToList: string;
	edit?: string;
	archived: string;
	archive: string;
	restore: string;
	archiveTitle: string;
	archiveBody: string;
	archiveConfirm: string;
	archivedDone: string;
	restoredDone: string;
};

/** Teks tombol dan konfirmasi Hapus yang sama untuk semua data master. */
export function removeTexts(name: string): NonNullable<ManagedTexts['remove']> {
	return { ...removalText, body: format(removalText.body, { name }) };
}

export function managedTexts(text: ArchiveVocabulary, name: string): ManagedTexts {
	return {
		details: text.details,
		retry: text.retry,
		backToList: text.backToList,
		edit: text.edit,
		archivedBadge: text.archived,
		archive: { label: text.archive, title: text.archiveTitle, body: format(text.archiveBody, { name }), confirm: text.archiveConfirm, done: text.archivedDone },
		restore: { label: text.restore, done: text.restoredDone }
	};
}
