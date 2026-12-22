"""Peta izin terpusat produk Management: setiap izin, labelnya, dan kelompoknya; kunci disimpan di peran dan tidak pernah berubah arti."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Permission:
    key: str
    label: str
    explanation: str


@dataclass(frozen=True)
class Group:
    key: str
    label: str
    permissions: tuple[Permission, ...]


GROUPS: tuple[Group, ...] = (
    Group(
        "business",
        "Usaha",
        (
            Permission("business.view", "Lihat usaha", "Membuka ringkasan dan laporan usaha ini."),
            Permission("business.manage", "Kelola usaha", "Mengubah nama usaha, menautkan dan melepas toko kasir, serta mengatur cabang."),
            Permission("member.manage", "Kelola anggota dan peran", "Mengundang orang, mengatur perannya, dan mencabut aksesnya."),
        ),
    ),
    Group(
        "ledger",
        "Pembukuan",
        (
            Permission("ledger.view", "Lihat pembukuan", "Membuka jurnal, buku besar, dan neraca saldo."),
            Permission("ledger.record", "Catat jurnal", "Mencatat jurnal manual dan jurnal balik."),
            Permission("ledger.accounts", "Kelola bagan akun", "Menambah, mengganti nama, dan mengarsipkan akun, serta pemetaan metode bayar."),
            Permission("ledger.close", "Tutup dan buka periode", "Mengunci periode supaya tidak bisa diubah, dan membukanya kembali."),
            Permission("tax.manage", "Kelola pajak", "Mengatur setelan pajak cabang dan mencatat setoran pajak."),
        ),
    ),
    Group(
        "operations",
        "Operasional",
        (
            Permission("expense_category.manage", "Kelola kategori pengeluaran", "Membuat kategori pengeluaran sendiri dan memasangnya ke pengeluaran dari kasir."),
            Permission("supplier.manage", "Kelola pemasok", "Menambah, mengubah, dan mengarsipkan pemasok."),
            Permission("payable.record", "Catat tagihan dan pembelian tempo", "Mencatat tagihan dan pembelian yang belum dibayar."),
            Permission("payable.pay", "Bayar tagihan dan hutang", "Mencatat pembayaran tagihan dan hutang, sekali atau dicicil."),
            Permission("other_receipt.record", "Catat penerimaan lain", "Mencatat uang masuk selain penjualan."),
            Permission("operating_expense.record", "Catat pengeluaran operasional", "Mencatat biaya operasional yang dibayar langsung dari kas atau rekening."),
        ),
    ),
    Group(
        "payroll",
        "Penggajian",
        (
            Permission("payroll.view", "Lihat penggajian", "Membuka tarif gaji, perhitungan, dan slip gaji karyawan."),
            Permission("payroll.manage", "Kelola penggajian", "Mengatur tarif gaji, komponen, dan menyusun perhitungan gaji."),
            Permission("payroll.approve", "Setujui dan bayar gaji", "Menyetujui perhitungan gaji dan mencatat pembayarannya."),
        ),
    ),
)

# Peran sistem Pemilik selalu memegang semua izin, termasuk izin yang ditambahkan setelah usahanya dibuat.
OWNER_ROLE_KEY = "owner"

ALL_KEYS: frozenset[str] = frozenset(permission.key for group in GROUPS for permission in group.permissions)

# Izin bertindak sudah termasuk melihat yang ditindak, supaya peran tidak perlu diberi izin lihat terpisah.
IMPLIES: dict[str, str] = {
    "business.manage": "business.view",
    "member.manage": "business.view",
    "ledger.record": "ledger.view",
    "ledger.accounts": "ledger.view",
    "ledger.close": "ledger.view",
    "tax.manage": "ledger.view",
    "payroll.manage": "payroll.view",
    "payroll.approve": "payroll.view",
}


def effective(granted: frozenset[str]) -> frozenset[str]:
    """Izin yang berlaku: yang diberikan ke peran, ditambah izin lihat yang tercakup olehnya."""
    return granted | frozenset(IMPLIES[key] for key in granted if key in IMPLIES)
