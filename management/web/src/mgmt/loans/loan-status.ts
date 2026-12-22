import { todayIso } from '$lib/date/range';
import { loanText } from '../text';
import type { Loan } from './api';

/** Status yang dibaca pengguna beserta tanda bila perlu perhatian. */
export function loanStatus(loan: Loan): { label: string; danger: boolean } {
	if (loan.voided) return { label: loanText.statusVoid, danger: false };
	if (Number(loan.remaining) <= 0) return { label: loanText.statusPaid, danger: false };
	if (loan.due_on !== null && loan.due_on < todayIso()) return { label: loanText.overdue, danger: true };
	return { label: loanText.statusOpen, danger: false };
}
