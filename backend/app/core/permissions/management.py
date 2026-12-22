from app.core.permissions.model import Group, Permission, Section

GROUP_KEY = "management"

GROUP = Group(GROUP_KEY, "Management", (
    Section("Pengelolaan usaha", (
        Permission("management.masuk", "Masuk ke Management", "Masuk ke Management (pembukuan, laporan keuangan, pajak, dan proyeksi usaha) dengan nama pengguna dan kata sandi akun ini. Izin ini hanya untuk membuka Management; apa yang boleh dilihat dan diubah diatur Administrator Utama di Management, menu Anggota. Toko ini harus sudah diaktifkan di Management."),
        Permission("management.tautkan", "Aktifkan toko di Management", "Mengaktifkan toko ini di Management untuk pertama kali, sekaligus menjadi Administrator Utama di sana, yaitu yang mengatur peran orang lain. Data penjualan, pengeluaran, stok, dan absensi toko lalu dibaca Management secara berkala. Berikan hanya kepada pemilik atau pengelola yang dipercaya."),
    )),
))
