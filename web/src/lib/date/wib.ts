import { fromDate, getLocalTimeZone, parseDateTime } from '@internationalized/date';

const INPUT_LENGTH = 'YYYY-MM-DDTHH:MM'.length;

/** An instant as the text a datetime-local input shows, in the zone of the device, like every clock the web shows. */
export function toWibInput(iso: string | null): string {
	if (!iso) return '';
	return fromDate(new Date(iso), getLocalTimeZone()).toString().slice(0, INPUT_LENGTH);
}

/** The text of a datetime-local input read in the zone of the device and turned back into an instant; empty is null. */
export function fromWibInput(text: string): string | null {
	const value = text.trim();
	return value ? parseDateTime(value).toDate(getLocalTimeZone()).toISOString() : null;
}
