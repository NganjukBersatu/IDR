import { api } from '$lib/api';
import { userMessage } from '$lib/api/user-message';
import type { SessionDay, SessionDayPage } from '$lib/api/types';
import { collectPages } from '../manage/collect';
import { pageSize } from '$lib/components/pager/size.svelte';
import type { DateRange } from '$lib/date/range';
import { rangeParams } from '../report/report.svelte';
import { sessionDaysText } from '$lib/text/session-days';

/** The days with sessions inside the range of the session history, newest first. */
export class SessionDaysState {
	data = $state<SessionDayPage | null>(null);
	loading = $state(true);
	error = $state('');
	page = $state(1);
	private token = 0;

	constructor(private readonly range: () => DateRange | null) {}

	/** Back to the first page, for a range or branch that has just changed. */
	restart(): Promise<void> {
		this.page = 1;
		return this.load();
	}

	setPage(page: number): void {
		this.page = page;
		void this.load();
	}

	/** Every day of the range, for a download. */
	exportRows(): Promise<SessionDay[]> {
		const range = rangeParams(this.range());
		return collectPages(async (page, size) => {
			const result = await api.sessions.days({ ...range, page, size });
			return { items: result.items, total: result.total };
		});
	}

	refresh(): Promise<void> {
		return this.load(true);
	}

	async load(quiet = false): Promise<void> {
		const token = ++this.token;
		if (!quiet) {
			this.loading = true;
			this.error = '';
		}
		try {
			const data = await api.sessions.days({ ...rangeParams(this.range()), page: this.page, size: pageSize.value });
			if (token === this.token) this.data = data;
		} catch (error) {
			if (token !== this.token || quiet) return;
			this.data = null;
			this.error = userMessage(error, sessionDaysText.loadFailed);
		} finally {
			if (token === this.token) this.loading = false;
		}
	}
}
