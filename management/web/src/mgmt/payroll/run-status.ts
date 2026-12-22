import type { RunSummary } from './api';

/** Status yang dilihat pengguna: gaji disetujui yang sudah dibayar penuh disebut lunas. */
export function runStatus(run: RunSummary): string {
	if (run.status === 'approved' && Number(run.paid_amount) >= Number(run.total_net)) return 'paid';
	return run.status;
}
