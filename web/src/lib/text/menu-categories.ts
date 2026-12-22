/** The sentences of the menu categories, added, edited, and removed from a dialog of their own list. */
export const menuCategoryText = {
	title: 'Kategori menu',
	description: 'Kategori mengelompokkan menu dan menentukan bagian penyiapan yang membuatnya, sehingga tiket pesanan sampai ke printer yang tepat.',
	descriptionCashier: 'Kategori mengelompokkan menu; tiketnya ke Bar atau Dapur diatur di Cabang, tab Perangkat.',
	removeTitle: 'Hapus kategori?',
	categoryName: 'Nama kategori',
	nameRequired: 'Nama kategori wajib diisi. Isi nama kelompok menu, misalnya Minuman.',
	addCategory: 'Tambah kategori',
	dialogDescription: 'Kategori mengelompokkan menu dan menentukan bagian penyiapan yang membuatnya. Bagian penyiapannya diatur di Pengaturan Bagian Penyiapan.',
	dialogDescriptionCashier: 'Kategori mengelompokkan menu. Tiket Bar dan Dapur diatur di Cabang, tab Perangkat.',
	nameExample: 'Minuman',
	saveFailed: 'Gagal menyimpan kategori.',
	removeFailed: 'Gagal menghapus kategori.',
	categorySaved: 'Kategori {name} tersimpan.',
	categoryRemoved: 'Kategori {name} dihapus.',
	categoryRemoveNote: 'Kategori **{name}** dihapus beserta pengaturan bagian penyiapannya. Kategori yang masih dipakai menu ditolak.',
	categoryInUse: 'Kategori ini dipakai {count} menu, jadi belum bisa dihapus. Pindahkan menunya ke kategori lain dulu.',
	categoryAdded: 'Kategori {name} ditambahkan.'
} as const;
