import { parseDate } from '@internationalized/date';
import type { FilterValues } from '$lib/components/filter/types';
import { SESSION_DAY_PARAMS } from '$lib/nav/pages';

/** The branch and day carried in the address, as filter values; a missing or malformed part is left out. */
export function sessionDaySeed(params: URLSearchParams): FilterValues {
	const seed: FilterValues = {};
	const branch = params.get(SESSION_DAY_PARAMS.branch);
	const day = params.get(SESSION_DAY_PARAMS.day);
	if (branch) seed['cabang'] = branch;
	if (day) {
		try {
			seed['rentang'] = { from: parseDate(day).toString(), to: parseDate(day).toString() };
		} catch {
			// An address with a bad date opens the list as usual.
		}
	}
	return seed;
}
