"""Bagan akun bawaan: hanya akun yang terisi otomatis dari data POS dan modul produk, dengan nama bahasa pemilik usaha.

Beban seperti sewa, listrik, atau internet sengaja tidak disediakan; kategori pengeluaran buatan pemilik menjadi akun bebannya sendiri.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DefaultAccount:
    system_key: str
    code: str
    kind: str
    name: str


DEFAULTS: tuple[DefaultAccount, ...] = (
    DefaultAccount("cash_drawer", "1-1000", "asset", "Kas Laci"),
    DefaultAccount("petty_cash", "1-1010", "asset", "Uang Belanja"),
    DefaultAccount("owner_cash", "1-1020", "asset", "Kas Setoran"),
    DefaultAccount("bank", "1-1100", "asset", "Bank dan Dompet Digital"),
    DefaultAccount("accounts_receivable", "1-1200", "asset", "Piutang Usaha"),
    DefaultAccount("employee_receivables", "1-1250", "asset", "Piutang Karyawan"),
    DefaultAccount("inventory", "1-1300", "asset", "Persediaan"),
    DefaultAccount("fixed_assets", "1-2000", "asset", "Aset Tetap"),
    DefaultAccount("accumulated_depreciation", "1-2900", "asset", "Akumulasi Penyusutan"),
    DefaultAccount("accounts_payable", "2-1000", "liability", "Hutang Usaha"),
    DefaultAccount("accrued_expenses", "2-1100", "liability", "Utang Biaya"),
    DefaultAccount("goods_received_unbilled", "2-1150", "liability", "Barang Diterima Belum Ditagih"),
    DefaultAccount("tax_payable", "2-1200", "liability", "Hutang Pajak Penjualan"),
    DefaultAccount("salary_payable", "2-1300", "liability", "Hutang Gaji"),
    DefaultAccount("social_security_payable", "2-1310", "liability", "Hutang BPJS"),
    DefaultAccount("employee_income_tax_payable", "2-1320", "liability", "Hutang PPh 21"),
    DefaultAccount("loans", "2-2000", "liability", "Pinjaman"),
    DefaultAccount("owner_capital", "3-1000", "equity", "Modal Disetor"),
    DefaultAccount("owner_drawings", "3-1100", "equity", "Prive"),
    DefaultAccount("retained_earnings", "3-2000", "equity", "Laba Ditahan"),
    DefaultAccount("sales_revenue", "4-1000", "income", "Pendapatan Penjualan"),
    DefaultAccount("service_revenue", "4-1100", "income", "Pendapatan Service"),
    DefaultAccount("other_income", "4-9000", "income", "Pendapatan Lain-lain"),
    DefaultAccount("cost_of_goods_sold", "5-1000", "cogs", "Harga Pokok Penjualan"),
    DefaultAccount("salary_expense", "6-1000", "expense", "Beban Gaji"),
    DefaultAccount("social_security_expense", "6-1010", "expense", "Beban BPJS"),
    DefaultAccount("transaction_fee_expense", "6-1100", "expense", "Biaya Transaksi"),
    DefaultAccount("depreciation_expense", "6-1200", "expense", "Beban Penyusutan"),
    DefaultAccount("inventory_loss_expense", "6-1300", "expense", "Susut Persediaan"),
    DefaultAccount("research_expense", "6-1400", "expense", "Beban Uji Coba Menu"),
    DefaultAccount("cash_difference", "6-1500", "expense", "Selisih Kas"),
    DefaultAccount("interest_expense", "6-1600", "expense", "Beban Bunga"),
    DefaultAccount("asset_disposal_loss", "6-1700", "expense", "Rugi Pelepasan Aset"),
    DefaultAccount("other_operating_expense", "6-9000", "expense", "Beban Operasional Lain"),
)

# Akun uang yang boleh dipilih sebagai sumber atau tujuan dana (pembayaran hutang, penerimaan lain).
CASH_KEYS: tuple[str, ...] = ("cash_drawer", "petty_cash", "owner_cash", "bank")

SYSTEM_KEYS: frozenset[str] = frozenset(account.system_key for account in DEFAULTS)
