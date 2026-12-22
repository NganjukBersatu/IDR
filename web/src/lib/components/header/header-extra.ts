import { getContext, setContext, type Snippet } from 'svelte';

const KEY = Symbol('page-header-extra');

/** Tombol tambahan dari kerangka aplikasi (misalnya Panduan di Management) yang ikut sebaris dengan tombol setiap halaman. */
export function setHeaderExtra(extra: Snippet): void {
	setContext(KEY, extra);
}

export function headerExtra(): Snippet | undefined {
	return getContext<Snippet | undefined>(KEY);
}
