import type { PayableKind, StatusFilter } from './api';

/** Pilihan daftar tagihan; disimpan selama sesi supaya kembali dari detail tidak mengulang pilihan. */
class PayableFilterState {
	status = $state<StatusFilter>('open');
	kind = $state<PayableKind | ''>('');
}

export const payableFilter = new PayableFilterState();
