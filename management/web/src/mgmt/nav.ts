import type { Brand } from '$lib/brand/brand';
import type { NavEntry, NavLeaf, SidebarBrand, SidebarProfile } from '$lib/components/sidebar/types';
import { brandImages } from './client-brand-images';
import { assetText, businessText, capitalText, cashProjectionText, componentText, employeeText, expenseCategoryText, ledgerText, loanText, managementText, moneyInText, moneyOutText, membersText, obligationText, openingBalanceText, operatingExpenseText, otherReceiptText, payableText, payrollText, profitProjectionText, reportText, startGuideText, supplierText, taxText } from './text';

/** Identitas di sidebar: nama produk dan usaha yang sedang dibuka. */
export function managementBrand(brand: Brand, businessName: string | null): SidebarBrand {
	const images = brandImages(brand);
	return {
		logo: images.logo,
		logoDark: images.logoDark,
		logoAlt: brand.name,
		icon: images.icon,
		title: managementText.productName,
		subtitle: businessName ?? brand.name
	};
}

export const managementNav: NavEntry[] = [
	{ href: '/', label: managementText.overview, icon: 'ti-chart-pie', permission: 'business.view', exact: true },
	{ href: '/panduan', label: startGuideText.title, icon: 'ti-route', permission: 'business.view' },
	{
		key: 'laporan',
		label: reportText.group,
		icon: 'ti-report-money',
		items: [
			{ href: '/laporan/laporan-keuangan', label: reportText.financialStatements, permission: 'ledger.view' },
			{ href: '/laporan/laba-rugi', label: reportText.profitAndLoss, permission: 'ledger.view' },
			{ href: '/laporan/perubahan-modal', label: reportText.equityChanges, permission: 'ledger.view' },
			{ href: '/laporan/beban-operasional', label: reportText.operatingExpensesReport, permission: 'ledger.view' },
			{ href: '/laporan/penjualan-per-kategori', label: reportText.categorySales, permission: 'ledger.view' },
			{ href: '/laporan/laba-per-menu', label: reportText.categoryProfit, permission: 'ledger.view' },
			{ href: '/laporan/posisi-keuangan', label: reportText.financialPosition, permission: 'ledger.view' },
			{ href: '/laporan/arus-kas', label: reportText.cashFlow, permission: 'ledger.view' },
			{ href: '/laporan/proyeksi-kas', label: cashProjectionText.title, permission: 'ledger.view' },
			{ href: '/laporan/proyeksi-laba', label: profitProjectionText.title, permission: 'ledger.view' }
		]
	},
	{ href: '/pajak', label: taxText.title, icon: 'ti-receipt-tax', permission: 'ledger.view' },
	{
		key: 'uang-keluar',
		label: moneyOutText.group,
		icon: 'ti-file-invoice',
		items: [
			{ href: '/pengeluaran', label: operatingExpenseText.title, permission: 'operating_expense.record' },
			{ href: '/kategori-pengeluaran', label: expenseCategoryText.title, permission: 'expense_category.manage' },
			{ href: '/tagihan', label: payableText.title, permission: 'payable.record' },
			{ href: '/pemasok', label: supplierText.title, permission: 'supplier.manage' }
		]
	},
	{
		key: 'uang-masuk',
		label: moneyInText.group,
		icon: 'ti-building-bank',
		items: [
			{ href: '/penerimaan-lain', label: otherReceiptText.title, permission: 'other_receipt.record' },
			{ href: '/modal', label: capitalText.title, permission: 'ledger.view' },
			{ href: '/pinjaman', label: loanText.title, permission: 'ledger.view' }
		]
	},
	{
		key: 'penggajian',
		label: payrollText.group,
		icon: 'ti-users-group',
		items: [
			{ href: '/penggajian', label: payrollText.runs, permission: 'payroll.view' },
			{ href: '/penggajian/karyawan', label: employeeText.title, permission: 'payroll.view' },
			{ href: '/penggajian/komponen', label: componentText.title, permission: 'payroll.view' }
		]
	},
	{
		key: 'pembukuan',
		label: ledgerText.group,
		icon: 'ti-book',
		items: [
			{ href: '/pembukuan/catat-jurnal', label: ledgerText.record, permission: 'ledger.record' },
			{ href: '/pembukuan/jurnal', label: ledgerText.journals, permission: 'ledger.view' },
			{ href: '/pembukuan/buku-besar', label: ledgerText.ledger, permission: 'ledger.view' },
			{ href: '/pembukuan/neraca-saldo', label: ledgerText.trialBalance, permission: 'ledger.view' },
			{ href: '/pembukuan/mutasi-stok', label: ledgerText.stock, permission: 'ledger.view' },
			{ href: '/aset', label: assetText.title, permission: 'ledger.view' },
			{ href: '/hutang-piutang', label: obligationText.title, permission: 'ledger.view' },
			{ href: '/pembukuan/akun', label: ledgerText.accounts, permission: 'ledger.view' },
			{ href: '/pembukuan/metode-bayar', label: ledgerText.paymentMethods, permission: 'ledger.view' },
			{ href: '/pembukuan/saldo-awal', label: openingBalanceText.title, permission: 'ledger.view' },
			{ href: '/pembukuan/tutup-buku', label: ledgerText.periods, permission: 'ledger.view' }
		]
	},
	{ href: '/anggota', label: membersText.title, icon: 'ti-users', permission: 'member.manage' },
	{ href: '/usaha', label: businessText.title, icon: 'ti-building-store', permission: 'business.manage' }
];

/** Entri tampil bila peran akun di usaha aktif memuat izinnya; server tetap menolak data bagi yang tidak berizin. */
export function visibleFor(permissions: ReadonlySet<string>): (leaf: NavLeaf) => boolean {
	return (leaf) => leaf.permission !== undefined && permissions.has(leaf.permission);
}

/** Izin yang dibutuhkan sebuah rute; sumbernya sidebar, supaya Panduan tidak punya daftar izin sendiri. Rute di luar sidebar tidak bersyarat di sini dan dijaga halamannya sendiri. */
export function permissionForHref(href: string): string | undefined {
	const leaves = managementNav.flatMap((entry) => ('items' in entry ? entry.items : [entry]));
	return leaves.find((leaf) => leaf.href === href)?.permission;
}

/** Menu samping dengan jalan kembali ke web admin kasir di urutan teratas, bila alamatnya sudah diketahui. */
export function navWithCashier(adminUrl: string | null | undefined): NavEntry[] {
	if (!adminUrl) {
		return managementNav;
	}
	return [{ href: `${adminUrl}/admin/dashboard`, label: managementText.cashierAdmin, icon: 'ti-device-desktop', permission: 'business.view' }, ...managementNav];
}

/** Tautan akun di bawah sidebar, di posisi yang sama dengan Profil di web admin. */
export function managementProfile(displayName: string | undefined): SidebarProfile {
	return { href: '/akun', label: managementText.profile, subtitle: displayName, icon: 'ti-user-circle' };
}
