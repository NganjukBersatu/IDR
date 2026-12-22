/** Every sentence of signing in and out. */
export const authText = {
	login: {
		pageTitle: 'Masuk - {brand}',
		heading: 'Masuk sebagai admin',
		logoAlt: 'Logo {brand}',
		username: { label: 'Nama pengguna', placeholder: 'Masukkan nama pengguna', required: 'Nama pengguna belum diisi. Masukkan nama pengguna Anda.' },
		password: { label: 'Kata sandi', placeholder: 'Masukkan kata sandi', required: 'Kata sandi belum diisi. Masukkan kata sandi Anda.' },
		remember: 'Ingat saya',
		rememberHint: 'Tetap masuk selama 30 hari. Jangan dicentang di perangkat bersama.',
		submit: 'Masuk',
		submitting: 'Memproses...',
		forgotPassword: 'Lupa kata sandi? Hubungi pemilik untuk mengatur ulang.',
		noWebAccess: 'Akun ini tidak punya akses ke web.'
	},
	signOutTitle: 'Keluar dari akun?',
	signOutBody: 'Anda perlu masuk lagi untuk memakai web ini.',
	signOutUnsavedBody: 'Perubahan yang belum disimpan akan hilang, dan Anda perlu masuk lagi untuk memakai web ini.',
	signOutConfirm: 'Keluar',
	signOutFailed: 'Gagal keluar. Periksa koneksi, lalu coba lagi.',
	noAccessTitle: 'Tidak punya akses',
	noAccessBody: 'Peran akun ini tidak diizinkan membuka halaman tersebut. Hubungi pemilik bila akses ini dibutuhkan.',
	noAccessBack: 'Kembali ke {page}'
} as const;
