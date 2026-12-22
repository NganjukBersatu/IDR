import type { AccountKind } from './api';

/** Akun kewajiban, modal, dan pendapatan bersaldo normal di kredit; ditampilkan positif supaya terbaca wajar oleh pemilik. */
const CREDIT_NORMAL: ReadonlySet<AccountKind> = new Set(['liability', 'equity', 'income']);

export function shownBalance(kind: AccountKind, debitMinusCredit: string): number {
	const value = Number(debitMinusCredit);
	const shown = CREDIT_NORMAL.has(kind) ? -value : value;
	// Nol negatif dari pembalikan tanda tidak pernah tampil sebagai "Rp -0".
	return shown === 0 ? 0 : shown;
}

/** Bulan kalender sebagai rentang [awal, awal bulan berikutnya). */
export function monthRange(month: string): { start: string; end: string } {
	const [year, monthNumber] = month.split('-').map(Number) as [number, number];
	const next = monthNumber === 12 ? `${year + 1}-01` : `${year}-${String(monthNumber + 1).padStart(2, '0')}`;
	return { start: `${month}-01`, end: `${next}-01` };
}
