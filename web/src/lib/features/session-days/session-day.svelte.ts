import { api } from '$lib/api';
import { userMessage } from '$lib/api/user-message';
import type { SessionDay, SessionHistoryRow } from '$lib/api/types';
import { isDay } from '$lib/date/range';
import { SoldItemsState } from '../sold-items/sold-items.svelte';
import { sessionDaysText } from '$lib/text/session-days';

// Satu hari kerja tidak punya lebih dari ini sesi; batas ini sama dengan ukuran halaman terbesar server.
const MAX_SESSIONS = 100;

/** One business day: the menus sold across its sessions and the sessions themselves. */
export class SessionDayState {
	readonly valid: boolean;
	summary = $state<SessionDay | null>(null);
	sessions = $state<SessionHistoryRow[] | null>(null);
	error = $state('');
	readonly sold: SoldItemsState;

	constructor(readonly day: string) {
		this.valid = isDay(day);
		this.sold = new SoldItemsState((page, size) => api.sessions.soldItems({ start: day, end: day, page, size }));
	}

	load(): Promise<unknown> {
		return Promise.all([this.sold.restart(), this.loadSessions(), this.loadSummary()]);
	}

	refresh(): Promise<unknown> {
		return Promise.all([this.sold.refresh(), this.loadSessions(), this.loadSummary()]);
	}

	private async loadSummary(): Promise<void> {
		try {
			this.summary = (await api.sessions.days({ start: this.day, end: this.day, page: 1, size: 1 })).items[0] ?? null;
		} catch {
			// Ringkasan hanya pelengkap; menu terjual dan daftar sesi tetap tampil dan memuat galatnya sendiri.
		}
	}

	private async loadSessions(): Promise<void> {
		try {
			this.sessions = (await api.sessions.history({ start: this.day, end: this.day, size: MAX_SESSIONS })).items;
			this.error = '';
		} catch (error) {
			this.error = userMessage(error, sessionDaysText.sessionsLoadFailed);
		}
	}
}
