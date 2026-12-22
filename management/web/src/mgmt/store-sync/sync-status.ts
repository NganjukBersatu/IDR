import { formatDateTime } from '$lib/format/datetime';
import { format } from '$lib/text/format';
import type { LinkedStore } from '$mgmt/api';
import { businessText as text } from '$mgmt/text';

export type SyncStatus = { text: string; danger: boolean; needsSetup: boolean };

/** Kabar data satu toko: setup awal sekali lewat tombol, sesudahnya mengikuti kasir otomatis. */
export function syncStatus(store: LinkedStore): SyncStatus {
	const needsSetup = store.linked && !store.following;
	if (store.failing) {
		return { text: needsSetup ? text.setupFailing : text.syncFailing, danger: true, needsSetup };
	}
	if (store.following && store.last_success_at) {
		return { text: format(text.autoSynced, { time: formatDateTime(store.last_success_at) }), danger: false, needsSetup };
	}
	return { text: store.last_success_at ? text.setupUnfinished : text.neverSynced, danger: false, needsSetup };
}
