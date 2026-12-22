/** Panduan bawaan setiap halaman Management; usaha boleh menggantinya dari tombol Panduan. */

const APP_GROUP = '/(app)';
const OVERVIEW_KEY = 'overview';

/** Kunci panduan dari id rute: "/(app)/pembukuan/jurnal/[id]" menjadi "pembukuan.jurnal.id". */
export function guideKey(routeId: string | null): string {
	const path = (routeId ?? '').replace(APP_GROUP, '').replace(/[[\]]/g, '').replace(/^\/+|\/+$/g, '');
	return path === '' ? OVERVIEW_KEY : path.replaceAll('/', '.');
}

const LIST_FALLBACK = [
	'1. Baca judul dan keterangan di bagian atas halaman untuk mengetahui isi halaman ini.',
	'2. Gunakan **Filter** atau pencarian untuk mempersempit data.',
	'3. Klik satu baris untuk membuka rinciannya.',
	'4. Klik **Ubah panduan** untuk menulis langkah yang sesuai dengan cara kerja usaha Anda.'
].join('\n');

const FORM_FALLBACK = [
	'1. Isi setiap kolom. Kolom bertanda * wajib diisi.',
	'2. Klik tombol simpan di bagian bawah formulir.',
	'3. Klik **Batal** atau tombol kembali bila tidak jadi. Isian yang belum disimpan tidak tercatat.'
].join('\n');

const DETAIL_FALLBACK = [
	'1. Halaman ini menampilkan rincian satu data.',
	'2. Gunakan tombol di bagian atas untuk mengubah, membatalkan, atau menghapusnya bila tersedia.',
	'3. Klik tombol kembali untuk kembali ke daftar.'
].join('\n');

/** Bagian akhir kunci yang menandai halaman formulir. */
const FORM_SEGMENTS: ReadonlySet<string> = new Set(['baru', 'ubah', 'bayar', 'setor', 'lepas', 'syarat-gaji', 'tambah-komponen']);
/** Bagian akhir kunci yang menandai halaman rincian satu data. */
const DETAIL_SEGMENTS: ReadonlySet<string> = new Set(['id', 'month', 'line']);

function fallbackGuide(key: string): string {
	const last = key.split('.').at(-1) ?? '';
	if (FORM_SEGMENTS.has(last)) return FORM_FALLBACK;
	if (DETAIL_SEGMENTS.has(last)) return DETAIL_FALLBACK;
	return LIST_FALLBACK;
}

const GUIDES: Record<string, string[]> = {
	overview: [
		'Halaman ini merangkum kondisi usaha dari data kasir.',
		'1. Kartu di bagian atas menampilkan kas dan rekening, total utang, laba bersih bulan ini, susut dan selisih, serta nilai buku aset.',
		'2. Grafik di bawahnya menampilkan laba rugi bulan ini, laba per bulan, kas masuk dan keluar, serta perkiraan kas.',
		'3. Bila angkanya masih kosong, buka **Pengaturan Usaha** lalu klik **Ambil data awal**. Sesudahnya data kasir masuk otomatis.',
		'4. Bila ada bagian **Langkah berikutnya**, klik **Buka** untuk melengkapinya. Urutan lengkapnya ada di menu **Panduan**.',
		'5. Untuk berpindah usaha, pilih usaha di bagian atas menu.'
	],
	panduan: [
		'1. Ikuti tahap dari atas ke bawah. Usaha yang baru dibuat masih kosong sampai data awal tokonya diambil.',
		'2. Klik **Tunjukkan caranya** untuk dipandu ke tombol yang perlu diklik, atau **Buka** untuk langsung ke halamannya.',
		'3. Langkah bertanda **Selesai** sudah terisi. Langkah tanpa tanda diperiksa sendiri.',
		'4. Langkah per cabang ada di rincian toko pada **Pengaturan Usaha**.'
	],
	akun: [
		'1. Halaman ini menampilkan nama akun Management Anda dan cara Anda masuk.',
		'2. Di bagian **Usaha**, klik **Buka** untuk berpindah ke usaha lain yang bisa Anda buka.',
		'3. Untuk keluar, gunakan tombol keluar di bagian bawah menu.'
	],
	anggota: [
		'1. Izin membuka Management diberi di web admin kasir: buka **Peran dan Izin**, centang **Masuk ke Management** pada perannya, lalu simpan.',
		'2. Orang dengan peran itu langsung muncul di sini, di bagian **Menunggu peran**. Klik namanya, pilih peran dan cabang yang boleh dibuka, lalu klik **Simpan**.',
		'3. Peran di sini yang menentukan apa saja yang boleh dilihat dan diubah. Di tab **Peran**, klik **Peran baru** untuk membuat peran dan memilih izinnya.',
		'4. Klik seorang anggota lalu **Ubah** untuk mengganti peran atau cabangnya.',
		'5. Klik **Cabut akses** bila orang itu tidak lagi boleh membuka Management.'
	],
	usaha: [
		'1. Ubah **Nama usaha** di bagian Identitas usaha, lalu klik **Simpan**.',
		'2. Klik **Ambil data awal** sekali setelah toko ditautkan. Sesudahnya setiap perubahan di kasir masuk otomatis; kolom **Status data** menampilkan waktu data terakhir masuk.',
		'3. Klik **Tambah toko** untuk menautkan toko lain milik usaha ini.',
		'4. Klik satu toko untuk melihat langkah yang perlu dilengkapi di setiap cabangnya.'
	],
	'usaha.toko.id': [
		'1. Data toko ini masuk otomatis dari kasir. **Ambil data awal** hanya muncul bila data awalnya belum lengkap.',
		'2. Ikuti **Langkah 1** dan **Langkah 2**: periksa Bagan Akun, lalu lengkapi metode bayar, saldo awal, karyawan, aset, pinjaman, tagihan, dan gaji setiap cabang.',
		'3. Klik **Tunjukkan caranya** untuk dipandu, atau **Buka** untuk langsung ke halamannya.',
		'4. Klik **Lepas tautan toko** hanya bila toko ini tidak lagi menjadi bagian usaha. Anda diminta mengetik nama tokonya, dan data lama tetap tersimpan.'
	],
	pajak: [
		'1. Klik **Filter** lalu pilih **Tahun** untuk melihat rekap pajak penjualan per masa pajak.',
		'2. Kolom **Belum disetor** menunjukkan pajak yang masih harus disetor untuk setiap masa pajak.',
		'3. Setelah menyetor ke daerah, klik **Catat setoran**, pilih cabang, masa pajak, tanggal setor, dan kas atau rekening yang dipakai, lalu klik **Simpan setoran**.',
		'4. Setoran yang salah dicatat dapat dibatalkan dari **Riwayat setoran** dengan **Batalkan setoran**.',
		'5. Gunakan **Simulasi pajak** untuk membandingkan beberapa tarif. Simulasi tidak mengubah pengaturan kasir.'
	],
	tagihan: [
		'1. Klik **Tagihan baru** untuk mencatat tagihan biaya atau pembelian tempo.',
		'2. Klik **Filter** lalu pilih **Status**, **Jenis**, atau **Cabang** untuk menyaring daftar. Tagihan diurutkan dari jatuh tempo terdekat.',
		'3. Klik satu tagihan untuk membuka rinciannya dan mencatat pembayaran.'
	],
	'tagihan.baru': [
		'1. Pilih **Cabang**, **Jenis**, dan **Pemasok**.',
		'2. Isi **Tanggal dokumen**, **Nomor dokumen** bila ada, dan **Keterangan**.',
		'3. Pilih **Isi pembelian**: bahan stok atau bukan bahan stok. Untuk bukan bahan stok, pilih **Kategori pengeluaran**.',
		'4. Isi **Nominal** dan **Jatuh tempo**, lalu klik **Simpan tagihan**.'
	],
	'tagihan.id': [
		'1. Periksa rincian tagihan: pemasok, nominal, yang sudah dibayar, dan sisanya.',
		'2. Klik **Bayar**, isi tanggal bayar, kas atau rekening yang dipakai, dan jumlahnya, lalu klik **Simpan pembayaran**. Tagihan boleh dibayar bertahap.',
		'3. Pembayaran yang salah dapat dibatalkan dengan **Batalkan pembayaran**.',
		'4. Klik **Ubah** untuk memperbaiki data tagihan, atau **Batalkan tagihan** bila tagihan itu tidak berlaku.'
	],
	'tagihan.id.ubah': [
		'1. Perbaiki data tagihan yang perlu diubah.',
		'2. Klik **Simpan tagihan** untuk menyimpan perubahan.',
		'3. Klik tombol kembali bila tidak jadi mengubah.'
	],
	pemasok: [
		'1. Klik **Pemasok baru**, isi **Nama pemasok**, cabang, dan nomor telepon bila ada, lalu klik **Simpan pemasok**.',
		'2. Klik **Ubah** untuk memperbaiki data pemasok.',
		'3. Klik **Arsipkan** bila pemasok tidak dipakai lagi. Pemasok yang diarsipkan tidak muncul di pilihan tagihan baru.',
		'4. Buka tab **Diarsipkan** lalu klik **Pulihkan** untuk memakainya lagi.'
	],
	penggajian: [
		'1. Klik **Hitung gaji**, pilih **Cabang**, **Awal periode**, dan **Akhir periode**, lalu klik **Hitung**.',
		'2. Gaji dihitung sebagai draf dari kehadiran, lembur, dan denda terlambat di kasir serta tarif yang Anda isi untuk tiap karyawan.',
		'3. Klik satu perhitungan untuk memeriksa slip, menyetujui, dan mencatat pembayarannya.'
	],
	'penggajian.baru': [
		'1. Pilih **Cabang**, **Awal periode**, dan **Akhir periode**. Satu perhitungan paling lama 62 hari.',
		'2. Klik **Hitung**. Gaji semua karyawan aktif di cabang itu dihitung sebagai draf.',
		'3. Draf masih bisa diperiksa dan dihitung ulang sebelum disetujui.'
	],
	'penggajian.id.bayar': [
		'1. Isi tanggal bayar, kas atau rekening yang dipakai, dan jumlah yang dibayarkan.',
		'2. Klik tombol simpan. Gaji boleh dibayar bertahap sampai sisanya nol.',
		'3. Pembayaran yang salah dapat dibatalkan dari halaman perhitungan gajinya.'
	],
	'penggajian.karyawan.baru': [
		'1. Pilih **Pengguna kasir** supaya kehadiran, lembur, dan denda terlambatnya diambil dari kasir. Pilih cabang bila diminta.',
		'2. Untuk karyawan tanpa akun kasir, ganti **Sumber data**, lalu isi nama, cabang, dan tanggal masuk.',
		'3. Klik **Tambah karyawan**, lalu atur tarif gajinya.'
	],
	'penggajian.karyawan.id.syarat-gaji': [
		'1. Isi **Berlaku mulai**, **Dasar gaji** (bulanan, harian, atau per jam), dan **Besar gaji**.',
		'2. Isi **Upah lembur per jam** bila lembur dibayar; jam lemburnya diambil dari kasir.',
		'3. Untuk gaji bulanan, isi **Potongan per hari tidak masuk** bila tidak masuk tanpa keterangan dipotong.',
		'4. Klik **Simpan**. Tarif lama tetap dipakai untuk periode sebelum tanggal berlaku.'
	],
	'penggajian.karyawan.id.tambah-komponen': [
		'1. Pilih **Nama komponen**, lalu isi nominal atau persennya.',
		'2. Isi **Berlaku mulai**. Kosongkan **Berakhir** bila berlaku terus.',
		'3. Klik **Pasang komponen**.'
	],
	'penggajian.komponen.baru': [
		'1. Isi **Nama komponen**, lalu pilih **Jenis** dan **Cara hitung**. Keduanya tidak bisa diubah setelah disimpan.',
		'2. Untuk potongan, pilih **Dicatat sebagai** sesuai tujuan uangnya.',
		'3. Klik **Simpan komponen**, lalu pasang ke karyawan dari halaman karyawannya.'
	],
	'penggajian.id': [
		'1. Periksa **Ringkasan** dan daftar **Slip gaji**. Slip bertanda belum lengkap berarti tarif gaji karyawannya belum diatur; buka slipnya lalu klik **Atur karyawan**.',
		'2. Setelah data dilengkapi, klik **Hitung ulang**.',
		'3. Bila sudah benar, klik **Setujui**.',
		'4. Klik **Bayar gaji**, isi tanggal bayar, kas atau rekening, dan jumlahnya, lalu klik **Simpan pembayaran**.',
		'5. Klik **Batalkan perhitungan** bila perhitungan ini tidak dipakai.'
	],
	'penggajian.id.slip.line': [
		'1. Slip ini menampilkan pendapatan, potongan, dan gaji bersih satu karyawan. Hari hadir, jam lembur, dan potongan terlambat berasal dari kasir.',
		'2. Bila slip bertanda belum lengkap, klik **Atur karyawan**, isi tarif gajinya, lalu hitung ulang dari halaman perhitungan gajinya.',
		'3. Klik tombol kembali untuk melihat slip karyawan lain.'
	],
	'penggajian.karyawan': [
		'1. Klik **Tambah karyawan**. Pilih **Pengguna kasir** supaya kehadiran, lembur, dan denda terlambatnya diambil dari kasir, atau **Tanpa akun kasir**.',
		'2. Isi nama, cabang, dan tanggal masuk, lalu klik **Simpan**.',
		'3. Klik satu karyawan untuk mengatur tarif gaji, upah lembur, serta tunjangan dan potongannya.',
		'4. Klik **Filter** lalu pilih **Tampilkan** untuk melihat karyawan yang sudah keluar.'
	],
	'penggajian.karyawan.id': [
		'1. Klik **Ubah** untuk memperbaiki data karyawan, termasuk tanggal keluar.',
		'2. Klik **Atur tarif baru**, isi **Berlaku mulai**, **Dasar gaji**, dan **Besar gaji**. **Upah lembur per jam** dan **Potongan per hari tidak masuk** boleh dikosongkan bila tidak dipakai. Tarif lama tetap tersimpan di **Riwayat tarif**.',
		'3. Klik **Pasang komponen** untuk menambahkan tunjangan atau potongan beserta masa berlakunya.',
		'4. Klik **Akhiri** pada komponen yang tidak berlaku lagi.'
	],
	'penggajian.komponen': [
		'1. Klik **Komponen baru**, isi **Nama komponen**, **Jenis** (tunjangan atau potongan), dan **Cara hitung**.',
		'2. Untuk potongan, pilih **Dicatat sebagai**: pelunasan kasbon, denda, iuran BPJS, atau pajak penghasilan yang disetorkan usaha. Lalu klik **Simpan komponen**.',
		'3. Pasang komponen ke karyawan dari halaman karyawannya.',
		'4. Klik **Arsipkan** bila komponen tidak dipakai lagi.'
	],
	modal: [
		'1. Klik **Catat modal atau prive**.',
		'2. Pilih **Jenis**: setoran modal untuk uang yang ditanam ke usaha, prive untuk uang usaha yang diambil untuk keperluan pribadi.',
		'3. Isi tanggal, cabang, kas atau rekening, jumlah, dan keterangan, lalu klik **Simpan**.',
		'4. Catatan yang salah dapat dibatalkan dengan **Batalkan**. Catatan yang dibatalkan tetap tampil sebagai riwayat.'
	],
	pinjaman: [
		'1. Klik **Pinjaman baru**, isi pemberi pinjaman, cabang, pokok pinjaman, tanggal diterima, dan jatuh tempo.',
		'2. Pilih kas atau rekening tempat uang masuk. Centang **Sudah ada di Saldo Awal** untuk pinjaman lama yang sudah dimasukkan di Saldo Awal.',
		'3. Klik **Simpan pinjaman**.',
		'4. Klik satu pinjaman untuk mencatat cicilannya.'
	],
	'pinjaman.id': [
		'1. Periksa pokok pinjaman, pokok yang sudah dibayar, dan sisanya.',
		'2. Klik **Bayar cicilan**, isi tanggal bayar, bagian **Pokok** dan **Bunga**, serta kas atau rekening yang dipakai, lalu klik **Simpan cicilan**.',
		'3. Cicilan yang salah dapat dibatalkan dengan **Batalkan cicilan**.',
		'4. Klik **Batalkan pinjaman** bila pinjaman ini salah dicatat.'
	],
	aset: [
		'1. Klik **Aset baru**, isi nama aset, jenis, cabang, harga perolehan, nilai sisa, dan umur pakai dalam bulan.',
		'2. Isi **Mulai dipakai** dan pilih kas atau rekening pembayarnya. Untuk aset lama, pilih **Aset lama di Saldo Awal**.',
		'3. Klik **Simpan aset**. Penyusutan dibukukan otomatis setiap bulan. Pembelian yang tanggalnya sebelum tanggal Saldo Awal ditolak; catat sebagai **Aset lama di Saldo Awal**.',
		'4. Klik satu aset untuk melihat penyusutannya atau melepasnya.'
	],
	'aset.id': [
		'1. Periksa harga perolehan, akumulasi penyusutan, dan nilai buku aset ini.',
		'2. Bagian **Penyusutan** menampilkan penyusutan yang sudah dibukukan setiap bulan.',
		'3. Klik **Lepas aset** saat aset dijual atau tidak dipakai lagi. Isi tanggal dilepas dan hasil penjualan bila dijual.',
		'4. Klik **Batalkan aset** bila aset ini salah dicatat.'
	],
	'hutang-piutang': [
		'1. Kartu di bagian atas menampilkan total hutang, yang lewat jatuh tempo, dan total piutang per hari ini.',
		'2. Bagian **Hutang** merinci tagihan pemasok, pinjaman, serta gaji, BPJS, dan pajak yang belum dibayar.',
		'3. Bagian **Piutang** merinci bon kasir dan kasbon karyawan yang belum diterima.',
		'4. Pembayaran dicatat dari halaman Tagihan, Pinjaman, Proses Gaji, dan Pajak.',
		'5. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	pengeluaran: [
		'1. Klik **Catat pengeluaran**.',
		'2. Isi tanggal, cabang, keterangan, kategori, kas atau rekening yang dipakai membayar, dan jumlah. Tanpa kategori, biaya masuk ke Beban Operasional Lainnya.',
		'3. Klik **Simpan**. Pengeluaran langsung masuk ke pembukuan dan laporan beban operasional.',
		'4. Pengeluaran yang salah dapat dibatalkan dengan **Batalkan**; jurnalnya dibalik dan riwayatnya tetap tersimpan.',
		'5. Kategori dibuat di halaman **Kategori Pengeluaran**.'
	],
	'kategori-pengeluaran': [
		'1. Klik **Kategori baru**, isi **Nama kategori**, lalu klik **Simpan kategori**.',
		'2. Klik **Ubah** untuk mengganti nama kategori.',
		'3. Klik **Arsipkan** bila kategori tidak dipakai lagi. Kategori yang diarsipkan tidak muncul di pilihan baru, dan **Pulihkan** di tab **Diarsipkan** memunculkannya kembali.',
		'4. Kategori dipakai pada tagihan dan pengeluaran operasional, dan menjadi nama baris di laporan beban operasional.'
	],
	'penerimaan-lain': [
		'1. Klik **Catat penerimaan** untuk uang masuk selain penjualan kasir, misalnya sewa atau bunga.',
		'2. Isi tanggal, cabang, kas atau rekening tempat uang masuk, jenis pendapatan, jumlah, dan keterangan.',
		'3. Klik **Simpan**.',
		'4. Penerimaan yang salah dapat dibatalkan dengan **Batalkan**.'
	],
	'pembukuan.neraca-saldo': [
		'1. Klik **Filter** lalu pilih **Bulan** dan **Cabang**.',
		'2. Setiap baris menampilkan saldo awal, debit, kredit, dan saldo akhir satu akun.',
		'3. Total debit dan total kredit di bagian bawah selalu sama. Bila berbeda, periksa jurnal pada bulan itu.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'pembukuan.jurnal': [
		'1. Klik **Filter** lalu pilih **Bulan** dan **Cabang**, atau cari berdasarkan keterangan jurnal.',
		'2. Jurnal bertanda **Otomatis** berasal dari kasir dan pencatatan lain. Jurnal manual dibuat lewat Catat Jurnal.',
		'3. Klik satu jurnal untuk melihat baris debit dan kreditnya.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'pembukuan.jurnal.id': [
		'1. Halaman ini menampilkan ringkasan jurnal dan baris debit serta kreditnya.',
		'2. Jurnal manual yang salah dapat dibatalkan dengan **Batalkan jurnal**. Jurnal pembalik dicatat dan jurnal asli tetap tersimpan sebagai riwayat.',
		'3. Klik **Kembali ke Jurnal Umum** untuk melihat jurnal lain.'
	],
	'pembukuan.buku-besar': [
		'1. Pilih akun di bagian atas, lalu klik **Filter** untuk memilih **Bulan** dan **Cabang**.',
		'2. Daftar menampilkan setiap catatan pada akun itu beserta saldonya dari hari ke hari.',
		'3. Klik **Tampilkan lebih banyak** untuk melihat catatan berikutnya.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'pembukuan.mutasi-stok': [
		'1. Klik **Filter** lalu pilih **Bulan** dan **Cabang**.',
		'2. Setiap baris menampilkan jumlah dan nilai satu bahan: awal, masuk, keluar, dan akhir.',
		'3. Nilai memakai harga rata-rata dari setiap barang masuk di kasir.',
		'4. Data berasal dari barang masuk, pemakaian, dan bahan rusak yang dicatat di kasir.',
		'5. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'pembukuan.catat-jurnal': [
		'1. Isi tanggal, cabang, dan **Keterangan**.',
		'2. Pada setiap baris, pilih akun lalu isi debit atau kredit. Satu baris hanya berisi salah satunya.',
		'3. Klik **Tambah baris** bila perlu. Total debit dan total kredit harus sama.',
		'4. Klik **Simpan jurnal**.'
	],
	'pembukuan.akun': [
		'1. Daftar ini berisi akun yang dipakai pembukuan. Akun bertanda **Bawaan** dan **Otomatis** dibuat oleh sistem.',
		'2. Klik **Akun baru**, isi **Nama akun** dan **Jenis akun**, lalu klik **Simpan**.',
		'3. Klik **Arsipkan** bila akun buatan Anda tidak dipakai lagi, dan **Aktifkan lagi** untuk memakainya kembali. Akun bawaan dan otomatis tidak bisa diarsipkan.'
	],
	'pembukuan.metode-bayar': [
		'1. Setiap metode bayar kasir dicatat ke satu kas atau rekening.',
		'2. Pada kolom **Masuk ke**, pilih rekening tujuan untuk setiap metode bayar. Catatan lama ikut disesuaikan.',
		'3. Klik **Rekening baru** untuk menambah rekening atau dompet digital.',
		'4. Pilih **Kembalikan ke bawaan** untuk memakai tujuan bawaan lagi.'
	],
	'pembukuan.saldo-awal': [
		'1. Pilih **Cabang** dan isi **Tanggal saldo awal**, yaitu tanggal pembukuan di sini dimulai.',
		'2. Isi saldo setiap akun yang sudah ada sebelum tanggal itu. Kosongkan bila tidak ada saldo.',
		'3. Selisih antara aset dengan kewajiban dan modal dicatat ke Modal Disetor.',
		'4. Klik **Simpan saldo awal**.'
	],
	'pembukuan.tutup-buku': [
		'1. Daftar ini menampilkan setiap bulan beserta statusnya: terbuka atau ditutup.',
		'2. Klik **Tutup bulan** setelah catatan bulan itu selesai diperiksa. Bulan yang ditutup tidak bisa diubah.',
		'3. Perubahan dari kasir untuk bulan yang sudah ditutup dicatat di bulan berikutnya.',
		'4. Klik **Buka lagi** bila catatan bulan itu perlu diperbaiki.'
	],
	'laporan.laporan-keuangan': [
		'1. Klik **Filter** lalu pilih periode dan cabang.',
		'2. Laporan memuat laba rugi, perubahan modal, neraca, arus kas, dan catatannya dalam satu halaman.',
		'3. Klik **Cetak** untuk mencetak atau menyimpannya sebagai PDF.'
	],
	'laporan.laba-rugi': [
		'1. Klik **Filter** lalu pilih bulan dan cabang.',
		'2. Baca dari atas: pendapatan, harga pokok penjualan, laba kotor, beban operasional, lalu laba bersih.',
		'3. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.perubahan-modal': [
		'1. Klik **Filter** lalu pilih periode dan cabang.',
		'2. Laporan menampilkan modal awal, setoran, prive, dan laba pada periode itu sampai modal akhir.',
		'3. Bila laporan kosong, isi Saldo Awal atau catat setoran modal lebih dulu.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.beban-operasional': [
		'1. Klik **Filter** lalu pilih periode dan cabang.',
		'2. Setiap baris menampilkan satu akun beban, jumlahnya, jumlah pada periode sebelumnya, dan porsinya.',
		'3. Kartu di atas menampilkan total beban operasional dan perbandingannya dengan penjualan.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.penjualan-per-kategori': [
		'1. Klik **Filter** lalu pilih periode dan cabang.',
		'2. Setiap baris adalah satu tanggal, dan setiap kolom adalah satu kategori menu.',
		'3. Baris dan kolom **Total** menjumlahkan penjualan per kategori dan per tanggal.',
		'4. Klik **Unduh** lalu pilih PDF, Excel, atau CSV untuk mendapatkan rinciannya beserta jumlah yang terjual.'
	],
	'laporan.laba-per-menu': [
		'1. Klik **Filter** lalu pilih periode dan cabang.',
		'2. Kartu di atas menampilkan margin kotor, margin bersih, serta perbandingan modal dan beban dengan penjualan.',
		'3. Tabel menampilkan penjualan, modal, laba kotor, dan margin per kategori menu.',
		'4. Angka per kategori adalah perkiraan dari kasir, jadi bisa sedikit berbeda dari Laba Rugi.',
		'5. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.posisi-keuangan': [
		'1. Klik **Filter** lalu pilih bulan dan cabang. Bulan berjalan menampilkan posisi hari ini.',
		'2. Laporan menampilkan aset, kewajiban, dan modal usaha.',
		'3. Total aset harus sama dengan total kewajiban dan modal. Bila ada peringatan, ikuti petunjuknya.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.arus-kas': [
		'1. Klik **Filter** lalu pilih bulan dan cabang.',
		'2. Laporan menampilkan kas awal bulan, uang masuk dan keluar per kelompok, dan kas akhir bulan.',
		'3. Kelompoknya: kegiatan usaha, pembelian dan penjualan aset, serta modal dan pinjaman.',
		'4. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.proyeksi-kas': [
		'1. Klik **Filter** lalu pilih **Jangka waktu** dan cabang.',
		'2. Kartu di atas menampilkan kas hari ini dan rata-rata arus kas bersih per hari dari 28 hari terakhir.',
		'3. Tabel **Per minggu** menampilkan perkiraan kas awal, uang masuk, kewajiban jatuh tempo, dan kas akhir.',
		'4. Ini perkiraan. Kewajiban tanpa tanggal ditampilkan terpisah.',
		'5. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	],
	'laporan.proyeksi-laba': [
		'1. Klik **Filter** lalu pilih **Jangka waktu** dan cabang.',
		'2. Di bagian **Asumsi**, isi perubahan penjualan, harga bahan, gaji, atau biaya tetap, lalu klik **Hitung ulang**.',
		'3. Lihat perkiraan laba bersih per bulan dan penjualan impas, yaitu penjualan minimal supaya tidak rugi.',
		'4. Klik **Kembalikan asumsi** untuk kembali ke angka semula.',
		'5. Klik **Cetak** untuk mencetak halaman ini, atau **Unduh** lalu pilih PDF, Excel, atau CSV untuk mengolah angkanya di luar Management.'
	]
};

/** Panduan bawaan satu halaman; halaman yang belum punya memakai panduan umum. */
export function defaultGuide(key: string): string {
	return GUIDES[key]?.join('\n') ?? fallbackGuide(key);
}
