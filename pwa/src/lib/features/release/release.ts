import { RELEASE_FIXES, RELEASE_NOTES, RELEASE_REMOVED } from './release-notes';

import type { StringKey } from '$lib/text/strings';
import type { IconName } from '$lib/theme/icons';

export type ReleaseNote = { icon: IconName; key: StringKey };

export const PWA_RELEASE: { version: string; notes: readonly ReleaseNote[]; fixes: readonly ReleaseNote[]; removed: readonly ReleaseNote[] } = {
	version: __APP_VERSION__,
	notes: RELEASE_NOTES,
	fixes: RELEASE_FIXES,
	removed: RELEASE_REMOVED
};

/** Bagian setelah "Yang baru"; yang kosong tidak ditampilkan. */
export const PWA_RELEASE_SECTIONS: readonly { icon: IconName; title: StringKey; notes: readonly ReleaseNote[] }[] = [
	{ icon: 'ShieldCheck' as const, title: 'release_fixes_title' as const, notes: RELEASE_FIXES },
	{ icon: 'Trash' as const, title: 'release_removed_title' as const, notes: RELEASE_REMOVED }
].filter((section) => section.notes.length > 0);
